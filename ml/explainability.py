from .models import require_tensorflow


def signal_gradcam(model, signal, class_index=None, convolution_layer=None):
    """Return a normalized temporal Grad-CAM heatmap for a single ECG input."""
    tf = require_tensorflow()
    if convolution_layer is None:
        convolution_layer = next(
            layer.name for layer in reversed(model.layers)
            if isinstance(layer, tf.keras.layers.Conv1D)
        )
    grad_model = tf.keras.Model(
        model.inputs, [model.get_layer(convolution_layer).output, model.output]
    )
    sample = tf.convert_to_tensor(signal[None, ...], dtype=tf.float32)
    with tf.GradientTape() as tape:
        activations, predictions = grad_model(sample)
        selected = tf.argmax(predictions[0]) if class_index is None else class_index
        score = predictions[:, selected]
    gradients = tape.gradient(score, activations)
    weights = tf.reduce_mean(gradients, axis=1, keepdims=True)
    heatmap = tf.nn.relu(tf.reduce_sum(weights * activations, axis=-1))[0]
    heatmap = heatmap / (tf.reduce_max(heatmap) + tf.keras.backend.epsilon())
    heatmap = tf.image.resize(heatmap[None, :, None], (signal.shape[0], 1))[0, :, 0]
    return heatmap.numpy().tolist(), predictions[0].numpy().tolist()

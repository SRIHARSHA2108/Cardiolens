def require_tensorflow():
    try:
        import tensorflow as tf
    except ImportError as exc:
        raise RuntimeError("Install requirements-ml.txt to use the ML pipeline.") from exc
    return tf


def build_cnn_lstm(input_shape, class_count):
    """Compact 1D-CNN + bidirectional LSTM heartbeat classifier."""
    tf = require_tensorflow()
    inputs = tf.keras.Input(shape=input_shape, name="ecg")
    x = inputs
    for filters, kernel in ((32, 7), (64, 5), (128, 3)):
        x = tf.keras.layers.Conv1D(filters, kernel, padding="same", use_bias=False)(x)
        x = tf.keras.layers.BatchNormalization()(x)
        x = tf.keras.layers.Activation("relu")(x)
        x = tf.keras.layers.MaxPool1D(2)(x)
        x = tf.keras.layers.Dropout(0.15)(x)
    x = tf.keras.layers.Bidirectional(
        tf.keras.layers.LSTM(64, return_sequences=True), name="temporal_context"
    )(x)
    attention = tf.keras.layers.Dense(1, activation="tanh", name="temporal_attention")(x)
    attention = tf.keras.layers.Softmax(axis=1)(attention)
    x = tf.keras.layers.Multiply()([x, attention])
    x = tf.keras.layers.GlobalAveragePooling1D()(x)
    x = tf.keras.layers.Dense(64, activation="relu")(x)
    outputs = tf.keras.layers.Dense(class_count, activation="softmax", name="rhythm")(x)
    return tf.keras.Model(inputs, outputs, name="cardiolens_cnn_lstm")


def build_risk_lstm(feature_count, window_days=7):
    """Longitudinal model for labeled future-event/risk-window datasets."""
    tf = require_tensorflow()
    inputs = tf.keras.Input((window_days, feature_count), name="daily_features")
    x = tf.keras.layers.Masking()(inputs)
    x = tf.keras.layers.LSTM(64, return_sequences=True)(x)
    x = tf.keras.layers.Dropout(0.25)(x)
    x = tf.keras.layers.LSTM(32)(x)
    x = tf.keras.layers.Dense(32, activation="relu")(x)
    output = tf.keras.layers.Dense(1, activation="sigmoid", name="future_event_risk")(x)
    return tf.keras.Model(inputs, output, name="cardiolens_risk_lstm")

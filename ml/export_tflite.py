import argparse
from pathlib import Path
from .models import require_tensorflow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    tf = require_tensorflow()
    model = tf.keras.models.load_model(args.model)
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    target = Path(args.output or Path(args.model).with_suffix(".tflite"))
    target.write_bytes(converter.convert())
    print(f"Exported {target}")


if __name__ == "__main__":
    main()

"""Prepare local CSV data and the model, then start the Flask dashboard."""

from backend.data_preprocessing import prepare_dataset
from backend.train_model import train_and_save_model
from config import CLEAN_DATA_PATH, MODEL_PATH, SAMPLE_DATA_PATH


def main() -> None:
    cleaned = prepare_dataset(SAMPLE_DATA_PATH, CLEAN_DATA_PATH)
    model_bundle = train_and_save_model(cleaned, MODEL_PATH)
    print(f"Prepared {len(cleaned):,} readings in {CLEAN_DATA_PATH}")
    print(f"Saved trained model in {MODEL_PATH}")
    print(
        "Chronological test results: "
        f"MAE {model_bundle['metrics']['mae_kw']:.3f} kW, "
        f"RMSE {model_bundle['metrics']['rmse_kw']:.3f} kW"
    )

    from backend.app import app

    print("Dashboard available at http://127.0.0.1:5000")
    app.run(debug=True)


if __name__ == "__main__":
    main()

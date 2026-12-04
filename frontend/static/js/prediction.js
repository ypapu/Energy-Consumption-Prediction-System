(function () {
  async function refreshPrediction() {
    const app = window.EnergyApp;
    if (!app) return;
    try {
      const data = await app.getJson("/api/prediction/next-hour");
      if (document.getElementById("predicted-power")) {
        app.setText("predicted-power", app.formatNumber(data.predicted_power_kw, 2));
        app.setText("prediction-status", "Forecast ready");
        app.setText("prediction-target", `For ${app.formatTimestamp(data.target_datetime)}`);
        app.setText(
          "predicted-cost",
          `${data.currency_symbol}${app.formatNumber(data.estimated_cost, 2)}`
        );
      }
      if (data.model_metrics) {
        app.setText("model-mae", `${app.formatNumber(data.model_metrics.mae_kw, 3)} `);
        app.setText("model-rmse", `${app.formatNumber(data.model_metrics.rmse_kw, 3)} `);
        app.setText("model-test-count", app.formatNumber(data.model_metrics.testing_rows, 0));
      }
    } catch (error) {
      app.setText("prediction-status", "Forecast unavailable");
      app.showError(`Prediction unavailable: ${error.message}`);
    }
  }

  window.refreshEnergyPrediction = refreshPrediction;
})();

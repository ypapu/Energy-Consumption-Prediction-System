(function () {
  const app = window.EnergyApp;
  let chartData = null;
  let liveTimer = null;

  function addCell(row, value, className) {
    const cell = document.createElement("td");
    cell.textContent = value;
    if (className) cell.className = className;
    row.appendChild(cell);
  }

  function renderRecentReading(reading, prepend) {
    const body = document.getElementById("recent-readings");
    if (!body) return;
    const oldRow = Array.from(body.rows).find(row => row.dataset.timestamp === reading.timestamp);
    if (oldRow) oldRow.remove();
    if (body.querySelector(".table-empty")) body.replaceChildren();

    const row = document.createElement("tr");
    row.dataset.timestamp = reading.timestamp;
    addCell(row, app.formatTimestamp(reading.timestamp));
    addCell(row, `${app.formatNumber(reading.power_kw, 3)} kW`, "power-cell");
    addCell(row, `${app.formatNumber(reading.voltage_v, 1)} V`);
    addCell(row, `${app.formatNumber(reading.current_a, 1)} A`);
    addCell(row, `${app.formatNumber(reading.energy_kwh || reading.power_kw, 3)} kWh`);
    if (prepend) body.prepend(row);
    else body.appendChild(row);
    while (body.rows.length > 8) body.deleteRow(body.rows.length - 1);
  }

  function renderHistory(readings) {
    const body = document.getElementById("history-readings");
    if (!body) return;
    body.replaceChildren();
    readings.forEach(reading => {
      const row = document.createElement("tr");
      addCell(row, app.formatTimestamp(reading.timestamp));
      addCell(row, `${app.formatNumber(reading.power_kw, 3)} kW`, "power-cell");
      addCell(row, `${app.formatNumber(reading.energy_kwh, 3)} kWh`);
      addCell(row, `${app.formatNumber(reading.voltage_v, 1)} V`);
      addCell(row, `${app.formatNumber(reading.current_a, 1)} A`);
      addCell(row, `${app.formatNumber(reading.reactive_power_kvar, 3)} kvar`);
      addCell(row, app.formatNumber(reading.sub_metering_1, 0));
      addCell(row, app.formatNumber(reading.sub_metering_2, 0));
      addCell(row, app.formatNumber(reading.sub_metering_3, 0));
      body.appendChild(row);
    });
  }

  async function loadHistoryPage() {
    try {
      const response = await app.getJson("/api/history?limit=1000");
      renderHistory(response.readings);
      app.setText("history-count", `${response.count} readings`);
    } catch (error) {
      app.showError(`Reading history could not be loaded: ${error.message}`);
    }
  }

  function updateSummary(summary) {
    const symbol = summary.currency_symbol || "₹";
    app.setText("current-power", app.formatNumber(summary.latest_reading.power_kw, 3));
    app.setText("current-time", `Sample at ${app.formatTimestamp(summary.latest_reading.timestamp)}`);
    app.setText("today-energy", app.formatNumber(summary.today_energy_kwh, 2));
    app.setText("daily-cost", app.formatNumber(summary.today_estimated_cost, 2));
    app.setText("electricity-rate", `${symbol}${app.formatNumber(summary.electricity_rate, 2)}`);
    app.setText("cost-rate", `${symbol}${app.formatNumber(summary.electricity_rate, 2)}`);
    app.setText("total-cost", `${symbol}${app.formatNumber(summary.total_estimated_cost, 2)}`);
    app.setText(
      "current-time",
      `Sample at ${app.formatTimestamp(summary.latest_reading.timestamp)}`
    );
    if (summary.latest_reading) {
      renderRecentReading(summary.latest_reading, true);
    }
  }

  async function refreshLiveReading() {
    try {
      const response = await app.getJson("/api/current");
      const reading = response.reading;
      app.setText("current-power", app.formatNumber(reading.power_kw, 3));
      app.setText("current-time", `Sample at ${app.formatTimestamp(reading.timestamp)}`);
      renderRecentReading(reading, true);

      const today = await app.getJson("/api/today");
      app.setText("today-energy", app.formatNumber(today.energy_kwh, 2));
      app.setText("daily-cost", app.formatNumber(today.estimated_cost, 2));
      await refreshHourlyChart();
      if (window.refreshEnergyPrediction) {
        await window.refreshEnergyPrediction();
      }
      window.clearTimeout(liveTimer);
      liveTimer = window.setTimeout(
        refreshLiveReading,
        Math.max(1, response.next_update_seconds || 5) * 1000
      );
    } catch (error) {
      app.showError(`Simulated reading update failed: ${error.message}`);
      window.clearTimeout(liveTimer);
      liveTimer = window.setTimeout(refreshLiveReading, 5000);
    }
  }

  async function refreshHourlyChart() {
    const hourly = await app.getJson("/api/hourly");
    if (window.EnergyCharts) {
      window.EnergyCharts.singleSeries(
        "hourly-chart",
        hourly.readings,
        row => `${String(row.Hour).padStart(2, "0")}:00`,
        "energy_kwh",
        { type: "bar", name: "Hourly energy", color: "#347be0" }
      );
      window.EnergyCharts.singleSeries(
        "analytics-hourly-chart",
        hourly.readings,
        row => `${String(row.Hour).padStart(2, "0")}:00`,
        "energy_kwh",
        { type: "bar", name: "Hourly energy", color: "#347be0" }
      );
    }
  }

  async function refreshAllCharts() {
    try {
      const [daily, comparison] = await Promise.all([
        app.getJson("/api/daily"),
        app.getJson("/api/actual-vs-predicted")
      ]);
      chartData = { daily: daily.readings, comparison: comparison.readings };
      if (window.EnergyCharts) {
        window.EnergyCharts.singleSeries(
          "daily-chart",
          daily.readings,
          row => row.Date.slice(5),
          "energy_kwh",
          { type: "bar", name: "Daily energy", color: "#29a77a" }
        );
        window.EnergyCharts.singleSeries(
          "analytics-daily-chart",
          daily.readings,
          row => row.Date.slice(5),
          "energy_kwh",
          { type: "bar", name: "Daily energy", color: "#29a77a" }
        );
        window.EnergyCharts.comparison("comparison-chart", comparison.readings);
      }
    } catch (error) {
      app.showError(`Energy charts could not be loaded: ${error.message}`);
    }
  }

  async function refreshCost() {
    try {
      const cost = await app.getJson("/api/cost");
      const symbol = cost.currency_symbol || "₹";
      app.setText("total-cost", `${symbol}${app.formatNumber(cost.total_cost, 2)}`);
      app.setText("predicted-cost", `${symbol}${app.formatNumber(cost.predicted_cost, 2)}`);
      app.setText("cost-rate", `${symbol}${app.formatNumber(cost.electricity_rate, 2)}`);
    } catch (error) {
      app.showError(`Cost estimates could not be loaded: ${error.message}`);
    }
  }

  async function initializeDashboard() {
    try {
      const summary = await app.getJson("/api/summary");
      updateSummary(summary);
    } catch (error) {
      app.showError(`Dashboard summary unavailable: ${error.message}`);
    }
    await refreshLiveReading();
    await Promise.all([
      refreshHourlyChart().catch(error => app.showError(`Hourly chart unavailable: ${error.message}`)),
      refreshAllCharts(),
      refreshCost()
    ]);
    window.addEventListener("energy-chart-resize", redrawCharts);
  }

  function redrawCharts() {
    if (!chartData || !window.EnergyCharts) return;
    window.EnergyCharts.singleSeries(
      "daily-chart",
      chartData.daily,
      row => row.Date.slice(5),
      "energy_kwh",
      { type: "bar", name: "Daily energy", color: "#29a77a" }
    );
    window.EnergyCharts.singleSeries(
      "analytics-daily-chart",
      chartData.daily,
      row => row.Date.slice(5),
      "energy_kwh",
      { type: "bar", name: "Daily energy", color: "#29a77a" }
    );
    window.EnergyCharts.comparison("comparison-chart", chartData.comparison);
    refreshHourlyChart().catch(error => app.showError(error.message));
  }

  async function initializeAnalytics() {
    await Promise.all([
      refreshHourlyChart().catch(error => app.showError(`Hourly chart unavailable: ${error.message}`)),
      refreshAllCharts(),
      window.refreshEnergyPrediction ? window.refreshEnergyPrediction() : Promise.resolve()
    ]);
    window.addEventListener("energy-chart-resize", redrawCharts);
  }

  document.addEventListener("DOMContentLoaded", function () {
    if (!app) return;
    if (document.getElementById("current-power")) initializeDashboard();
    if (document.getElementById("analytics-hourly-chart")) initializeAnalytics();
    if (document.getElementById("history-readings")) loadHistoryPage();
  });
})();

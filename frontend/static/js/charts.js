(function () {
  const palette = ["#347be0", "#27a77a", "#8d6bd3"];
  const gridColor = "#eaf0f5";
  const textColor = "#8b99a9";

  function draw(canvasId, series, options) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !series || !series.length) return;
    const bounds = canvas.getBoundingClientRect();
    if (!bounds.width) return;

    const width = Math.max(260, bounds.width);
    const height = Math.max(210, bounds.height);
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const validValues = series.flatMap(item => item.values.map(point => Number(point.value)))
      .filter(value => Number.isFinite(value));
    if (!validValues.length) {
      ctx.fillStyle = textColor;
      ctx.font = "12px Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("No readings available", width / 2, height / 2);
      return;
    }

    const left = 44;
    const right = 12;
    const top = 14;
    const bottom = options.type === "bar" ? 45 : 38;
    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;
    const minValue = Math.min(0, ...validValues);
    const maxValue = Math.max(...validValues) || 1;
    const range = maxValue - minValue || 1;
    const axisMax = maxValue + range * 0.1;
    const axisMin = Math.min(0, minValue);
    const axisRange = axisMax - axisMin || 1;
    const y = value => top + ((axisMax - value) / axisRange) * plotHeight;
    const firstValues = series[0].values;
    const count = firstValues.length;

    ctx.font = "10px Segoe UI, sans-serif";
    ctx.lineWidth = 1;
    for (let tick = 0; tick <= 4; tick += 1) {
      const value = axisMin + (axisRange * tick) / 4;
      const position = y(value);
      ctx.strokeStyle = gridColor;
      ctx.beginPath();
      ctx.moveTo(left, position);
      ctx.lineTo(width - right, position);
      ctx.stroke();
      ctx.fillStyle = textColor;
      ctx.textAlign = "right";
      ctx.textBaseline = "middle";
      ctx.fillText(value.toFixed(value < 10 ? 1 : 0), left - 8, position);
    }

    if (options.type === "bar") {
      const item = series[0];
      const slotWidth = plotWidth / Math.max(count, 1);
      const barWidth = Math.max(2, Math.min(24, slotWidth * 0.58));
      item.values.forEach((point, index) => {
        const value = Number(point.value);
        const barHeight = Math.max(1, top + plotHeight - y(value));
        const x = left + slotWidth * index + (slotWidth - barWidth) / 2;
        ctx.fillStyle = item.color || palette[0];
        ctx.beginPath();
        ctx.roundRect(x, y(value), barWidth, barHeight, [3, 3, 0, 0]);
        ctx.fill();
      });
    } else {
      series.forEach((item, seriesIndex) => {
        ctx.strokeStyle = item.color || palette[seriesIndex % palette.length];
        ctx.lineWidth = 2;
        ctx.lineJoin = "round";
        ctx.lineCap = "round";
        ctx.beginPath();
        item.values.forEach((point, index) => {
          const value = Number(point.value);
          const x = left + (count <= 1 ? plotWidth / 2 : (plotWidth * index) / (count - 1));
          if (index === 0) ctx.moveTo(x, y(value));
          else ctx.lineTo(x, y(value));
        });
        ctx.stroke();
      });
    }

    const labelCount = Math.min(count, width < 480 ? 4 : 6);
    for (let labelIndex = 0; labelIndex < labelCount; labelIndex += 1) {
      const index = labelCount === 1
        ? 0
        : Math.round((labelIndex * (count - 1)) / (labelCount - 1));
      const point = firstValues[index];
      const x = left + (count <= 1 ? plotWidth / 2 : (plotWidth * index) / (count - 1));
      ctx.fillStyle = textColor;
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      ctx.fillText(String(point.label).slice(0, width < 480 ? 8 : 13), x, top + plotHeight + 10);
    }

    if (series.length > 1) {
      let legendX = left;
      const legendY = height - 8;
      ctx.font = "10px Segoe UI, sans-serif";
      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      series.forEach((item, index) => {
        const color = item.color || palette[index % palette.length];
        ctx.strokeStyle = color;
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(legendX, legendY);
        ctx.lineTo(legendX + 16, legendY);
        ctx.stroke();
        legendX += 22;
        ctx.fillStyle = textColor;
        ctx.fillText(item.name, legendX, legendY);
        legendX += ctx.measureText(item.name).width + 17;
      });
    }
  }

  function singleSeries(canvasId, rows, labelKey, valueKey, options) {
    draw(canvasId, [{
      name: options.name || "Energy",
      color: options.color || palette[0],
      values: rows.map(row => ({ label: labelKey(row), value: row[valueKey] }))
    }], options);
  }

  function comparison(canvasId, rows) {
    draw(canvasId, [
      {
        name: "Actual power",
        color: palette[0],
        values: rows.map(row => ({ label: row.timestamp.slice(5, 16), value: row.actual_power_kw }))
      },
      {
        name: "Predicted power",
        color: palette[1],
        values: rows.map(row => ({ label: row.timestamp.slice(5, 16), value: row.predicted_power_kw }))
      }
    ], { type: "line" });
  }

  window.EnergyCharts = { draw, singleSeries, comparison };
  window.addEventListener("resize", function () {
    window.dispatchEvent(new CustomEvent("energy-chart-resize"));
  });
})();


let energyChart = null;
let currentDevices = [];

function showError(message) {
    const box = document.getElementById("error-message");
    box.textContent = message;
    box.classList.remove("hidden");
}

function clearError() {
    document.getElementById("error-message").classList.add("hidden");
}

async function api(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.error || "Request failed");
    }

    return data;
}

function updateClock() {
    document.getElementById("clock").textContent =
        new Date().toLocaleString("en-IN", {
            timeZone: "Asia/Kolkata",
            dateStyle: "medium",
            timeStyle: "medium"
        });
}

async function loadDashboard() {
    try {
        clearError();

        const data = await api("/api/dashboard");

        document.getElementById("voltage").textContent =
            data.voltage;

        document.getElementById("current").textContent =
            data.current;

        document.getElementById("power").textContent =
            data.power;

        document.getElementById("today-energy").textContent =
            data.today_energy;

        document.getElementById("prediction").textContent =
            data.predicted_month + " kWh";

        document.getElementById("bill").textContent =
            "₹" + data.estimated_bill.toLocaleString("en-IN");

        document.getElementById("tariff").textContent =
            "Tariff: ₹" + data.tariff + " per kWh";

        currentDevices = data.devices;

        renderDevices(data.devices);
        renderReadings(data.readings);
        renderAnomalies(data.anomalies);
        renderChart(data.readings);

        renderDeviceOptions(data.devices);

    } catch (error) {
        showError(error.message);
    }
}

function renderDevices(devices) {
    const tbody = document.getElementById("device-list");

    if (!devices.length) {
        tbody.innerHTML = "<tr><td colspan='6'>No devices found</td></tr>";
        return;
    }

    tbody.innerHTML = devices.map(device => `
        <tr>
            <td>${escapeHTML(device.name)}</td>
            <td>${escapeHTML(device.category)}</td>
            <td>${device.rated_power} W</td>
            <td>${Number(device.energy).toFixed(3)} kWh</td>
            <td>
                <span class="status ${device.status.toLowerCase()}">
                    ${escapeHTML(device.status)}
                </span>
            </td>
            <td>
                <button class="control-btn"
                    onclick="toggleDevice(${device.id}, '${device.status}')">
                    ${device.status === "ON" ? "Turn OFF" : "Turn ON"}
                </button>
            </td>
        </tr>
    `).join("");
}

function renderDeviceOptions(devices) {
    const select = document.getElementById("device-id");
    const oldValue = select.value;

    select.innerHTML = devices.map(device => `
        <option value="${device.id}">
            ${escapeHTML(device.name)}
        </option>
    `).join("");

    if (devices.some(d => String(d.id) === oldValue)) {
        select.value = oldValue;
    }
}

function renderReadings(readings) {
    const tbody = document.getElementById("reading-list");

    if (!readings.length) {
        tbody.innerHTML = "<tr><td colspan='6'>No readings found</td></tr>";
        return;
    }

    tbody.innerHTML = readings.map(row => `
        <tr>
            <td>${escapeHTML(row.device || "Unknown")}</td>
            <td>${row.voltage} V</td>
            <td>${row.current} A</td>
            <td>${row.power} W</td>
            <td>${Number(row.energy).toFixed(4)} kWh</td>
            <td>${escapeHTML(row.created_at)}</td>
        </tr>
    `).join("");
}

function renderAnomalies(anomalies) {
    const box = document.getElementById("anomalies");

    if (!anomalies.length) {
        box.innerHTML = `
            <div class="safe-message">
                ✓ No high-power readings detected by the configured threshold.
            </div>
        `;
        return;
    }

    box.innerHTML = anomalies.map(item => `
        <div class="alert-item">
            <strong>⚠ ${escapeHTML(item.device)}</strong>
            ${escapeHTML(item.message)} — ${item.power} W
            <p>${escapeHTML(item.time)}</p>
        </div>
    `).join("");
}

function renderChart(readings) {
    const sorted = [...readings].reverse();

    const labels = sorted.map(row => row.created_at.slice(5, 16));
    const values = sorted.map(row => Number(row.power));

    const canvas = document.getElementById("energyChart");

    if (energyChart) {
        energyChart.destroy();
    }

    energyChart = new Chart(canvas, {
        type: "line",
        data: {
            labels: labels,
            datasets: [{
                label: "Power Usage (Watts)",
                data: values,
                borderColor: "#34d5d0",
                backgroundColor: "rgba(52,213,208,0.12)",
                fill: true,
                tension: 0.35,
                pointRadius: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: { color: "#edf4ff" }
                }
            },
            scales: {
                x: {
                    ticks: { color: "#9aacc4", maxTicksLimit: 8 },
                    grid: { color: "rgba(255,255,255,0.05)" }
                },
                y: {
                    beginAtZero: true,
                    ticks: { color: "#9aacc4" },
                    grid: { color: "rgba(255,255,255,0.08)" }
                }
            }
        }
    });
}

async function toggleDevice(id, currentStatus) {
    try {
        await api(`/api/device/${id}/status`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                status: currentStatus === "ON" ? "OFF" : "ON"
            })
        });

        await loadDashboard();

    } catch (error) {
        showError(error.message);
    }
}

document.getElementById("reading-form").addEventListener(
    "submit",
    async function(event) {
        event.preventDefault();

        const message = document.getElementById("form-message");
        message.textContent = "Saving...";

        const payload = {
            device_id: document.getElementById("device-id").value,
            voltage: document.getElementById("voltage-input").value,
            current: document.getElementById("current-input").value,
            power: document.getElementById("power-input").value
        };

        try {
            const result = await api("/api/readings", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            message.textContent =
                result.message + " (" + result.energy_kwh + " kWh)";

            await loadDashboard();

        } catch (error) {
            message.textContent = error.message;
        }
    }
);

function escapeHTML(value) {
    return String(value).replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}

async function checkHealth() {
    try {
        const data = await api("/health");

        document.getElementById("health-status").textContent =
            data.status.toUpperCase();

    } catch {
        document.getElementById("health-status").textContent =
            "CONNECTION ERROR";
    }
}

updateClock();
loadDashboard();
checkHealth();

setInterval(updateClock, 1000);
setInterval(loadDashboard, 30000);
setInterval(checkHealth, 60000);

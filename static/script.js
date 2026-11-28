const labels = [];
const temperatureData = [];
const peopleData = [];

const ctxTemp = document.getElementById("temperatureChart");
const ctxPeople = document.getElementById("peopleChart");

// =================================
// GRAFIK SUHU
// =================================

const temperatureChart = new Chart(ctxTemp, {
    type: "line",
    data: {
        labels: labels,
        datasets: [{
            label: "Suhu (°C)",
            data: temperatureData,
            borderColor: "#ef4444",
            backgroundColor: "#ef444420",
            fill: true,
            tension: 0.3
        }]
    },
    options: {
        responsive: true,
        animation: false
    }
});

// =================================
// GRAFIK JUMLAH ORANG
// =================================

const peopleChart = new Chart(ctxPeople, {
    type: "line",
    data: {
        labels: labels,
        datasets: [{
            label: "Jumlah Orang",
            data: peopleData,
            borderColor: "#2563eb",
            backgroundColor: "#2563eb20",
            fill: true,
            tension: 0.3
        }]
    },
    options: {
        responsive: true,
        animation: false,
        scales: {
            y: {
                beginAtZero: true,
                ticks: {
                    stepSize: 1
                }
            }
        }
    }
});

// =================================
// KONTROL MODE & KECEPATAN MANUAL
// =================================

let isDraggingSlider = false;

const fanSlider = document.getElementById("fan-slider");
const sliderValue = document.getElementById("slider-value");
const manualBox = document.getElementById("manual-control-box");
const btnAuto = document.getElementById("btn-auto");
const btnManual = document.getElementById("btn-manual");
const presetButtons = document.querySelectorAll(".btn-preset");

function updateControlUI(mode, manualSpeed) {
    const infoMode = document.getElementById("info-mode");
    const infoMethod = document.getElementById("info-method");

    if (mode === "MANUAL") {
        btnManual.classList.add("active");
        btnAuto.classList.remove("active");
        manualBox.classList.remove("disabled");
        fanSlider.disabled = false;
        presetButtons.forEach(btn => btn.disabled = false);

        if (infoMode) {
            infoMode.textContent = "MANUAL";
            infoMode.style.setProperty("color", "#f59e0b", "important");
        }
        if (infoMethod) {
            infoMethod.textContent = "MANUAL OVERRIDE (WEB)";
        }
    } else {
        btnAuto.classList.add("active");
        btnManual.classList.remove("active");
        manualBox.classList.add("disabled");
        fanSlider.disabled = true;
        presetButtons.forEach(btn => btn.disabled = true);

        if (infoMode) {
            infoMode.textContent = "OTOMATIS";
            infoMode.style.setProperty("color", "#16a34a", "important");
        }
        if (infoMethod) {
            infoMethod.textContent = "FUZZY LOGIC";
        }
    }

    if (!isDraggingSlider && manualSpeed !== undefined) {
        fanSlider.value = manualSpeed;
        sliderValue.textContent = manualSpeed;
    }
}

async function sendControlCommand(payload) {
    try {
        const response = await fetch("/api/control", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });

        const result = await response.json();

        if (result.status === "success") {
            updateControlUI(result.control.mode, result.control.manual_fan_speed);
            document.getElementById("fan-speed").textContent = result.control.fan_speed;

            const fanStatusElement = document.getElementById("fan-status");
            if (result.control.fan_speed > 0) {
                fanStatusElement.textContent = "ON";
                fanStatusElement.style.color = "#22c55e";
            } else {
                fanStatusElement.textContent = "OFF";
                fanStatusElement.style.color = "#ef4444";
            }
        }
    } catch (error) {
        console.error("Gagal mengirim perintah kontrol:", error);
    }
}

function setControlMode(mode) {
    const currentSliderSpeed = Number(fanSlider.value) || 0;
    updateControlUI(mode, currentSliderSpeed);
    sendControlCommand({
        mode: mode,
        manual_fan_speed: currentSliderSpeed
    });
}

function setPresetSpeed(speed) {
    fanSlider.value = speed;
    sliderValue.textContent = speed;
    sendControlCommand({
        mode: "MANUAL",
        manual_fan_speed: speed
    });
}

fanSlider.addEventListener("mousedown", () => { isDraggingSlider = true; });
fanSlider.addEventListener("touchstart", () => { isDraggingSlider = true; });

fanSlider.addEventListener("input", () => {
    sliderValue.textContent = fanSlider.value;
});

fanSlider.addEventListener("change", () => {
    isDraggingSlider = false;
    sendControlCommand({
        mode: "MANUAL",
        manual_fan_speed: Number(fanSlider.value)
    });
});

// =================================
// UPDATE FRAME KAMERA DARI VERCEL
// =================================

async function updateCameraFrame() {
    try {
        const res = await fetch("/api/camera_frame");
        if (!res.ok) return;
        const cam = await res.json();
        if (cam.frame) {
            document.getElementById("camera-stream").src = cam.frame;
        }
    } catch (e) {
        // Abaikan jika frame belum tersedia
    }
}

// =================================
// UPDATE DASHBOARD
// =================================

async function updateDashboard() {
    try {
        const response = await fetch("/api/data");

        if (!response.ok) {
            throw new Error("Gagal mengambil data");
        }

        const data = await response.json();

        // STATUS SISTEM / KONEKSI ESP32
        const statusBadge = document.getElementById("system-status");
        const statusText = document.getElementById("status-text");
        const infoEsp = document.getElementById("info-esp");

        if (data.esp_online) {
            statusBadge.classList.remove("offline");
            statusBadge.classList.add("online");
            statusText.textContent = "ESP32 ONLINE";
            if (infoEsp) {
                infoEsp.textContent = `ESP32 ONLINE (${data.esp_ip || "--"})`;
                infoEsp.style.color = "#16a34a";
            }
        } else {
            statusBadge.classList.remove("online");
            statusBadge.classList.add("offline");
            statusText.textContent = "ESP32 OFFLINE";
            if (infoEsp) {
                infoEsp.textContent = "ESP32 DEVKIT V1 (OFFLINE)";
                infoEsp.style.color = "#dc2626";
            }
        }

        // DATA SENSOR
        document.getElementById("temperature").textContent = data.temperature ?? "--";
        document.getElementById("humidity").textContent = data.humidity ?? "--";
        document.getElementById("people").textContent = data.people ?? 0;

        // STATUS KIPAS
        const fanSpeed = Number(data.fan_speed) || 0;
        const fanSpeedElement = document.getElementById("fan-speed");
        const fanStatusElement = document.getElementById("fan-status");

        fanSpeedElement.textContent = fanSpeed;

        if (fanSpeed > 0) {
            fanStatusElement.textContent = "ON";
            fanStatusElement.style.color = "#22c55e";
        } else {
            fanStatusElement.textContent = "OFF";
            fanStatusElement.style.color = "#ef4444";
        }

        // SINKRONISASI KONTROL MODE DARI SERVER
        if (data.mode) {
            updateControlUI(data.mode, data.manual_fan_speed);
        }

        // WAKTU
        document.getElementById("timestamp").textContent = data.timestamp ?? "--";

        // DATA GRAFIK
        const waktu = new Date().toLocaleTimeString();
        labels.push(waktu);
        temperatureData.push(Number(data.temperature) || 0);
        peopleData.push(Number(data.people) || 0);

        if (labels.length > 20) {
            labels.shift();
            temperatureData.shift();
            peopleData.shift();
        }

        temperatureChart.update();
        peopleChart.update();

    } catch (error) {
        console.error("Dashboard error:", error);
    }
}

// =================================
// UPDATE SETIAP 1.5 DETIK
// =================================

setInterval(() => {
    updateDashboard();
    updateCameraFrame();
}, 1500);

updateDashboard();
updateCameraFrame();

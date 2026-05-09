🚀 AI-Driven 6G Network Digital Twin

This project simulates a real-time AI-native 6G network environment, modeling user mobility, signal conditions, and key network KPIs with live visualization.

🧠 Key Features
Real-time network simulation
Intelligent base station assignment
SINR-based modeling
KPI tracking & prediction
3D visualization (WebGL)
Dynamic handover simulation
📊 Metrics Modeled
📶 SINR (Signal-to-Interference-plus-Noise Ratio)
📡 Throughput (Shannon Capacity)
⏱ Latency (Load-aware model)
🔁 Handover events
📉 Packet loss estimation
📊 Cell load distribution
🔮 Predicted SINR (AI-inspired model)
🏗 System Architecture
Users → Signal Calculation → SINR → KPI Engine
        ↓                    ↓
   gNB Assignment      Throughput / Latency
        ↓                    ↓
   Handover Logic       KPI Aggregation
        ↓
   Real-Time JSON Output → 3D Dashboard
⚙️ How It Works
Simulates multiple users and base stations
Calculates signal strength + interference
Assigns best gNB dynamically
Computes KPIs in real time
Streams data to a live dashboard
▶️ Run the Simulation
python main.py

Then open:

viewer.html
📈 Output Example
Avg Throughput: ~30 Mbps
Avg Latency: ~10–12 ms
Dynamic handovers based on mobility
Real-time SINR fluctuations
🎯 Use Cases
AI-native network research
6G system modeling
Network optimization studies
Digital twin simulations
🚀 Future Improvements
Reinforcement learning for handover optimization
Integration with Sionna-based PHY simulation
Multi-cell interference modeling
Real AI-based prediction models
👨‍💻 Author

Nithish J
M.Tech – AI-native 6G Networks

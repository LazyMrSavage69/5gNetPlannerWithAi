export const twin5gFixture = {
  source: "Adapted from ai-6g-digital-twin-main/live_data.json",
  defaultUeCount: 20,
  sampleCellLoad: [0.8, 0.15, 0.05],
  sampleUsers: [
    { id: 0, sinr: 4.0, throughput_mbps: 46.3, latency_ms: 4.4 },
    { id: 1, sinr: 8.0, throughput_mbps: 63.5, latency_ms: 2.2 },
    { id: 9, sinr: 15.2, throughput_mbps: 80.3, latency_ms: 0.8 },
  ],
  sampleKpis: {
    avg_throughput_mbps: 31.6,
    avg_latency_ms: 11.4,
  },
} as const;

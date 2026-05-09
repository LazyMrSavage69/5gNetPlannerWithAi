import jsPDF from "jspdf";

type ReportRow = Record<string, string | number | null | undefined>;

interface ReportData {
  rows: ReportRow[];
  projectName: string;
  userName: string;
  environment: string;
  cellType: string;
  coveragePercent: number;
  selectedColumns: string[];
}

const prettifyColumn = (name: string) => name.replace(/_/g, " ");

export const generatePDFReport = (data: ReportData): void => {
  const doc = new jsPDF({ orientation: "landscape", unit: "mm", format: "a4" });
  const pageW = doc.internal.pageSize.getWidth();
  const pageH = doc.internal.pageSize.getHeight();
  const margin = 14;
  const now = new Date();

  doc.setFillColor(15, 23, 42);
  doc.rect(0, 0, pageW, pageH, "F");

  doc.setFillColor(30, 64, 175);
  doc.rect(0, 0, pageW, 18, "F");
  doc.setFont("helvetica", "bold");
  doc.setFontSize(14);
  doc.setTextColor(255, 255, 255);
  doc.text("5G Network Planning Report", margin, 12);
  doc.setFont("helvetica", "normal");
  doc.setFontSize(9);
  doc.text(
    `Generated: ${now.toLocaleDateString()} ${now.toLocaleTimeString()}`,
    pageW - margin,
    12,
    { align: "right" },
  );

  let y = 28;
  const infoRows: [string, string][] = [
    ["Project", data.projectName || "Unnamed"],
    ["User", data.userName || "Unknown"],
    ["Environment", `${data.environment} / ${data.cellType}`],
    ["Coverage", `${data.coveragePercent.toFixed(1)}%`],
    ["Rows", String(data.rows.length)],
  ];

  doc.setFontSize(9);
  infoRows.forEach(([label, value], index) => {
    const col = index % 3;
    const row = Math.floor(index / 3);
    const x = margin + col * 90;
    const rowY = y + row * 8;
    doc.setTextColor(107, 114, 128);
    doc.text(`${label}:`, x, rowY);
    doc.setTextColor(255, 255, 255);
    doc.text(value, x + 28, rowY);
  });

  y += 20;

  const activeColumns = data.selectedColumns.length > 0
    ? data.selectedColumns
    : Object.keys(data.rows[0] ?? {});

  if (activeColumns.length === 0) {
    doc.setTextColor(255, 255, 255);
    doc.text("No report data available.", margin, y);
    doc.save(`5g-report-${(data.projectName || "project").replace(/\s+/g, "-")}.pdf`);
    return;
  }

  const colWidth = (pageW - margin * 2) / activeColumns.length;

  doc.setFillColor(30, 64, 175);
  doc.rect(margin, y, pageW - margin * 2, 8, "F");
  doc.setTextColor(255, 255, 255);
  doc.setFont("helvetica", "bold");
  doc.setFontSize(7.5);
  activeColumns.forEach((column, index) => {
    doc.text(prettifyColumn(column), margin + index * colWidth + 1.5, y + 5.5);
  });
  y += 8;

  doc.setFont("helvetica", "normal");
  doc.setFontSize(7.2);
  data.rows.forEach((row, rowIndex) => {
    if (y > pageH - 20) {
      doc.addPage();
      doc.setFillColor(15, 23, 42);
      doc.rect(0, 0, pageW, pageH, "F");
      y = 20;
    }

    if (rowIndex % 2 === 0) {
      doc.setFillColor(30, 41, 59);
      doc.rect(margin, y, pageW - margin * 2, 7, "F");
    }

    doc.setTextColor(203, 213, 225);
    activeColumns.forEach((column, colIndex) => {
      const raw = row[column];
      const value = raw === null || raw === undefined ? "-" : String(raw);
      doc.text(value.slice(0, 22), margin + colIndex * colWidth + 1.5, y + 5);
    });

    doc.setDrawColor(55, 65, 81);
    doc.line(margin, y + 7, pageW - margin, y + 7);
    y += 7;
  });

  doc.setFontSize(7);
  doc.setTextColor(75, 85, 99);
  doc.text(
    `5G Network Planning Platform - ${data.projectName} - ${now.toISOString().slice(0, 10)}`,
    pageW / 2,
    pageH - 6,
    { align: "center" },
  );

  doc.save(
    `5g-report-${(data.projectName || "project").replace(/\s+/g, "-")}-${now.toISOString().slice(0, 10)}.pdf`,
  );
};

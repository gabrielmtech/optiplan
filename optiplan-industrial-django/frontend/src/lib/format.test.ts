import { EMPTY, formatDate, formatNumber, formatPercent } from "./format";

describe("format", () => {
  it("formata números e decimais em pt-BR", () => {
    expect(formatNumber("5000.000")).toBe("5.000");
    expect(formatNumber(1234.567)).toBe("1.234,57");
  });
  it("valores ausentes ou inválidos viram traço", () => {
    for (const v of [null, undefined, "", "abc"]) expect(formatNumber(v as never)).toBe(EMPTY);
    expect(formatPercent(null)).toBe(EMPTY);
    expect(formatDate(null)).toBe(EMPTY);
  });
  it("OEE de 0 a 1 vira porcentagem", () => {
    expect(formatPercent("0.75000")).toBe("75%");
  });
  it("datas não sofrem deslocamento de fuso", () => {
    expect(formatDate("2026-12-01")).toBe("01/12/2026");
  });
});

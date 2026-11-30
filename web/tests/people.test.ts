import { describe, expect, it } from "vitest";

import { age, formatCep, formatCpf, formatDate, formatPhone, isValidCpf } from "../lib/people";

describe("formatos brasileiros", () => {
  it("formata CPF enquanto a pessoa digita", () => {
    expect(formatCpf("529")).toBe("529");
    expect(formatCpf("5299822")).toBe("529.982.2");
    expect(formatCpf("52998224725")).toBe("529.982.247-25");
    expect(formatCpf("529.982.247-2599")).toBe("529.982.247-25");
  });

  it("confere os dígitos do CPF", () => {
    expect(isValidCpf("529.982.247-25")).toBe(true);
    expect(isValidCpf("529.982.247-24")).toBe(false);
    expect(isValidCpf("111.111.111-11")).toBe(false);
    expect(isValidCpf("123")).toBe(false);
  });

  it("formata celular e fixo", () => {
    expect(formatPhone("11912345678")).toBe("(11) 91234-5678");
    expect(formatPhone("1134567890")).toBe("(11) 3456-7890");
    expect(formatPhone("119")).toBe("(11) 9");
  });

  it("formata CEP e datas", () => {
    expect(formatCep("08460010")).toBe("08460-010");
    expect(formatCep("0846")).toBe("0846");
    expect(formatDate("1990-05-01")).toBe("01/05/1990");
    expect(formatDate(null)).toBe("");
  });

  it("calcula a idade considerando o aniversário", () => {
    const today = new Date(2026, 10, 30);
    expect(age("2008-11-30", today)).toBe(18);
    expect(age("2008-12-01", today)).toBe(17);
    expect(age(null, today)).toBeNull();
  });
});

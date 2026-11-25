import { describe, expect, it } from "vitest";
import {
  HAND_CLASSES, allCards, availableCards, classIndex, comboCount, findDuplicates, generateHandClasses,
  gridLabel, hasDuplicates, labelsToRangeText, labelToCell, splitCards,
} from "./hands";

describe("hand classes", () => {
  it("has 169 unique labels in API order", () => {
    expect(HAND_CLASSES).toHaveLength(169);
    expect(new Set(HAND_CLASSES).size).toBe(169);
    expect(HAND_CLASSES[0]).toBe("AA");
    expect(HAND_CLASSES[1]).toBe("AKs");
    expect(HAND_CLASSES[13]).toBe("AKo");
    expect(HAND_CLASSES[14]).toBe("KK");
    expect(HAND_CLASSES[168]).toBe("22");
    expect(generateHandClasses()).toEqual([...HAND_CLASSES]);
  });
  it("puts suited above the diagonal and offsuit below", () => {
    expect(gridLabel(0, 12)).toBe("A2s");
    expect(gridLabel(12, 0)).toBe("A2o");
    expect(gridLabel(4, 5)).toBe("T9s");
    expect(gridLabel(5, 4)).toBe("T9o");
    for (let i = 0; i < 13; i++) expect(gridLabel(i, i)).toHaveLength(2);
  });
  it("maps labels to cells and back", () => {
    HAND_CLASSES.forEach((l, i) => {
      const [r, c] = labelToCell(l);
      expect(r * 13 + c).toBe(i);
      expect(gridLabel(r, c)).toBe(l);
      expect(classIndex(l)).toBe(i);
    });
    expect(() => classIndex("KAs")).toThrow();
  });
  it("counts 1326 combos total", () => {
    expect(HAND_CLASSES.reduce((a, l) => a + comboCount(l), 0)).toBe(1326);
  });
});

describe("range text", () => {
  it("emits labels in grid order", () => {
    expect(labelsToRangeText(["AKs", "AA", "22"])).toBe("AA, AKs, 22");
    expect(labelsToRangeText([])).toBe("");
  });
});

describe("cards", () => {
  it("has 52 cards", () => expect(new Set(allCards()).size).toBe(52));
  it("splits card strings", () => {
    expect(splitCards("Td7c2h")).toEqual(["Td", "7c", "2h"]);
    expect(splitCards("")).toEqual([]);
    expect(() => splitCards("Tx")).toThrow();
    expect(() => splitCards("T")).toThrow();
  });
  it("detects duplicates", () => {
    expect(hasDuplicates(["As", "Kd", "As"])).toBe(true);
    expect(findDuplicates(["As", "Kd", "As", "Kd"]).sort()).toEqual(["As", "Kd"]);
    expect(hasDuplicates(["As", "Kd"])).toBe(false);
  });
  it("excludes used cards from available", () => {
    const a = availableCards(["As", "Kd"]);
    expect(a).toHaveLength(50);
    expect(a).not.toContain("As");
  });
});

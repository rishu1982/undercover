import { expect, it } from "vitest";
import { day, money, time, words } from "./format";

it("formats money, codes and dates", () => {
  expect(money(1250)).toBe("$1,250.00");
  expect(words("emergency_medical")).toBe("Emergency medical");
  expect(day("2026-06-24")).toBe("Jun 24, 2026");
  expect(time("2026-12-22T19:00:21+00:00")).toMatch(/^\d{1,2}:00:21 [AP]M$/);
});

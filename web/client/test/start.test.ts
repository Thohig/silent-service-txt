import { describe, expect, it } from "vitest";
import { VERSION } from "../src/main";

describe("klienten", () => {
  it("har en version", () => {
    expect(VERSION).toMatch(/^\d+\.\d+\.\d+$/);
  });
});

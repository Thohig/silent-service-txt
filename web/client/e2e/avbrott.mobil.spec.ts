// Avbrotten där något har hänt under tiden, på telefonen (avbrott.ts).
import { test } from "@playwright/test";
import { dodOverfart, nyVarld } from "./avbrott";

test("förbindelsen dör tyst under en överfart: klienten går in igen av sig själv", async ({ page }) => { await dodOverfart(page); });

test("världen började om under avbrottet: skärmen säger det, skriver ut den nya ordern och börjar loggen om", async ({ page }) => { await nyVarld(page); });

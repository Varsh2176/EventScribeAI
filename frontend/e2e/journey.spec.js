import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import { expect, test } from "@playwright/test";

const samples = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../test-results/samples");
const fixtures = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../test-results/fixtures");

function writeFixtures() {
  fs.mkdirSync(fixtures, { recursive: true });
  fs.mkdirSync(samples, { recursive: true });
  const brief = path.join(fixtures, "coastal-brief.txt");
  const attendance = path.join(fixtures, "coastal-attendance.csv");
  fs.writeFileSync(
    brief,
    [
      "Synthetic Workshop on Coastal Sensors",
      "Date: 2026-04-18",
      "Venue: Harbour Hall",
      "Speaker: Dr. Lila Menon",
      "The workshop demonstrated a tide gauge for undergraduate students.",
    ].join("\n"),
    "utf8",
  );
  fs.writeFileSync(
    attendance,
    ["Name,Department,Status", "Asha Rao,ECE,Present", "Nitin Das,ECE,Present", "Meera Iyer,ECE,Absent"].join("\n"),
    "utf8",
  );
  return { brief, attendance };
}

test("registration through PDF and DOCX export", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop", "The full journey is recorded on the desktop project.");
  const { brief, attendance } = writeFixtures();
  const email = `e2e.${Date.now()}@example.com`;

  await page.goto("/signup");
  await expect(page.locator(".sidebar")).toHaveCount(0);
  await page.getByLabel("Full name").fill("E2E Organizer");
  await page.getByLabel("Email address").fill(email);
  const passwords = page.locator('input[autocomplete="new-password"]');
  await passwords.nth(0).fill("Report1234");
  await passwords.nth(1).fill("Report1234");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Workspace Dashboard" })).toBeVisible();

  await page.getByRole("main").getByRole("link", { name: "New Event Report" }).click();
  await page.getByPlaceholder("e.g., National Workshop on Generative AI & RAG").fill("Synthetic Workshop on Coastal Sensors");
  await page.locator('input[name="event_date"]').fill("2026-04-18");
  await page.getByPlaceholder("e.g., Seminar Hall B / Online Zoom").fill("Harbour Hall");
  await page.getByRole("button", { name: "Create Event & Continue to Upload" }).click();
  await expect(page.getByText("Drag & drop files here or click to browse")).toBeVisible();

  await page.locator('input[type="file"]').setInputFiles([brief, attendance]);
  await expect(page.getByText("coastal-brief.txt")).toBeVisible({ timeout: 120000 });
  await expect(page.getByText("coastal-attendance.csv")).toBeVisible();

  await page.getByRole("button", { name: "2. Verification Center" }).click();
  await expect(page.getByText("Human-in-the-Loop Verification Center")).toBeVisible();

  await page.getByRole("button", { name: "3. Analytics & Charts" }).click();
  await expect(page.getByText("Attendance Statistics")).toBeVisible();

  await page.getByRole("button", { name: "Generate Report" }).first().click();
  await page.getByText("Technical Workshop Report").first().click();
  await page.getByRole("button", { name: "Generate Evidence-Grounded Report" }).click();
  await page.waitForURL(/\/reports\//, { timeout: 180000 });
  await expect(page.getByText("MOCK OUTPUT", { exact: true })).toBeVisible();
  await expect(page.locator(".a4-page")).toBeVisible();

  const pdfDownload = page.waitForEvent("download");
  await page.getByRole("link", { name: "PDF", exact: true }).click();
  const pdf = await pdfDownload;
  const pdfPath = path.join(samples, "browser-coastal.pdf");
  await pdf.saveAs(pdfPath);

  const docxDownload = page.waitForEvent("download");
  await page.getByRole("link", { name: "DOCX", exact: true }).click();
  const docx = await docxDownload;
  const docxPath = path.join(samples, "browser-coastal.docx");
  await docx.saveAs(docxPath);

  const pdfBytes = fs.readFileSync(pdfPath);
  const docxBytes = fs.readFileSync(docxPath);
  expect(pdfBytes.subarray(0, 4).toString()).toBe("%PDF");
  expect(pdfBytes.length).toBeGreaterThan(1000);
  expect(docxBytes.subarray(0, 2).toString()).toBe("PK");
  expect(docxBytes.length).toBeGreaterThan(1000);

  await page.getByRole("link", { name: "Back to Workspace" }).click();
  await expect(page.getByRole("heading", { name: "Synthetic Workshop on Coastal Sensors" })).toBeVisible();
});

test("public pages fit the viewport", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Beyond Documentation. Towards Intelligence." })).toBeVisible();
  await expect(page.locator(".sidebar")).toHaveCount(0);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(1);
  await page.goto("/signin");
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  await page.goto("/signup");
  await expect(page.getByRole("heading", { name: "Create your workspace" })).toBeVisible();
});

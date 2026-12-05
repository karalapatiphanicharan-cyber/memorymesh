import { expect, test } from "@playwright/test";
import fs from "node:fs";

const API = process.env.E2E_API_URL ?? "http://127.0.0.1:8001";

function collectPageErrors(page: import("@playwright/test").Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  return errors;
}

test("every primary page loads without console errors", async ({ page }) => {
  const errors = collectPageErrors(page);

  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "Memory Overview" })).toBeVisible();
  await expect(page.getByText("TOTAL MEMORIES")).toBeVisible();
  await expect(page.getByText(/Full AI mode|Degraded mode/).first()).toBeVisible({
    timeout: 30_000,
  });

  await page.getByRole("link", { name: "AI Memory Chat" }).click();
  await expect(page.getByRole("heading", { name: "AI Memory Assistant" })).toBeVisible();

  await page.getByRole("link", { name: "Memory Explorer" }).click();
  await expect(page.getByRole("heading", { name: "Memory Explorer" })).toBeVisible();

  await page.getByRole("link", { name: "Memory Graph" }).click();
  await expect(page.getByRole("heading", { name: "Memory Graph" })).toBeVisible();

  await page.getByRole("link", { name: "Timeline" }).click();
  await expect(page.getByRole("heading", { name: "Memory Timeline" })).toBeVisible();

  await page.getByRole("link", { name: "Conflicts" }).click();
  await expect(page.getByRole("heading", { name: "Memory Conflicts" })).toBeVisible();

  await page.getByRole("link", { name: "Settings" }).click();
  await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible();

  await expect(page.getByText("Placeholder", { exact: false })).toHaveCount(0);
  expect(errors).toEqual([]);
});

test("memory creation persists, embeds, audits and is searchable", async ({
  page,
  request,
}) => {
  const unique = `E2E role ${Date.now()}`;

  await page.goto("/memories");
  await page.getByRole("button", { name: "Add memory" }).click();
  await page.locator("#memory-subject").fill("User");
  await page.locator("#memory-attribute").fill("E2E attribute");
  await page.locator("#memory-value").fill(unique);
  await page.getByRole("button", { name: "Create memory" }).click();
  await expect(page.getByText("Memory created", { exact: true })).toBeVisible();

  await page.getByPlaceholder(/Search title, subject/).fill(unique);
  await expect(page.getByText(unique).first()).toBeVisible();

  const listResponse = await request.get(
    `${API}/api/memories?search=${encodeURIComponent(unique)}&limit=10`,
  );
  expect(listResponse.ok()).toBeTruthy();
  const list = await listResponse.json();
  expect(list.total).toBe(1);
  const memoryId: string = list.items[0].memory_id;

  const eventResponse = await request.get(`${API}/api/events?memory_id=${memoryId}`);
  expect(eventResponse.ok()).toBeTruthy();
  expect((await eventResponse.json()).total).toBeGreaterThan(0);

  const embeddingResponse = await request.get(`${API}/api/embeddings/status`);
  expect(embeddingResponse.ok()).toBeTruthy();
  const embeddings = await embeddingResponse.json();
  expect(embeddings.memories_missing).toBe(0);

  // Archive the test memory so repeated runs do not accumulate records.
  const archive = await request.delete(`${API}/api/memories/${memoryId}`);
  expect(archive.ok()).toBeTruthy();
  const archived = await request.get(`${API}/api/memories/${memoryId}`);
  expect((await archived.json()).status).toBe("archived");
});

test("chat answers with citations, proposes a fact, and requires approval", async ({
  page,
  request,
}) => {
  const language = "Elixir";
  await page.goto("/chat");

  const composer = page.getByLabel("Message MemoryMesh");
  await composer.fill("Which university am I studying at?");
  await composer.press("Enter");
  await expect(page.getByText("SOURCES").first()).toBeVisible({ timeout: 45_000 });
  await expect(page.locator('a[href*="/memories?memory="]').first()).toBeVisible();

  await composer.fill("Which degree am I pursuing there?");
  await composer.press("Enter");
  await expect(page.getByText("SOURCES").nth(1)).toBeVisible({ timeout: 45_000 });

  const before = await request.get(
    `${API}/api/memories?search=${language}&limit=10`,
  );
  const beforeBody = await before.json();
  const existing = new Set(
    (beforeBody.items as Array<{ value: string }>).map((item) => item.value.toLowerCase()),
  );

  await composer.fill(`I started learning ${language}.`);
  await composer.press("Enter");
  await expect(page.getByText("New memory").first()).toBeVisible({ timeout: 45_000 });

  if (!existing.has(language.toLowerCase())) {
    await page.getByRole("button", { name: "Approve & save" }).first().click();
    await expect(page.getByText("Proposal applied")).toBeVisible({ timeout: 30_000 });

    const after = await request.get(`${API}/api/memories?search=${language}&limit=10`);
    const afterBody = await after.json();
    expect(
      (afterBody.items as Array<{ value: string }>).some((item) =>
        item.value.toLowerCase().includes(language.toLowerCase()),
      ),
    ).toBeTruthy();
  }

  // Deleting the conversation must not remove the permanent memory.
  await page.getByRole("button", { name: /^Delete / }).first().click();
  await expect(page.getByRole("heading", { name: "Delete this conversation?" })).toBeVisible();
  await page.getByRole("button", { name: "Delete conversation" }).click();
  await expect(page.getByText("No conversations yet.", { exact: false })).toBeVisible();

  const memories = await request.get(`${API}/api/memories?search=${language}&limit=10`);
  expect((await memories.json()).total).toBeGreaterThanOrEqual(1);
});

test("settings export downloads a valid JSON snapshot", async ({ page }) => {
  await page.goto("/settings");
  await page.getByRole("tab", { name: "Data management" }).click();

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Export JSON" }).click(),
  ]);
  const path = await download.path();
  expect(path).toBeTruthy();
  const payload = JSON.parse(fs.readFileSync(path!, "utf8"));
  expect(payload.product).toBe("MemoryMesh");
  expect(payload.memories.length).toBeGreaterThan(0);
  await expect(page.getByText("Workspace exported")).toBeVisible();
});

test("mobile navigation opens and routes", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/dashboard");
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Memory Explorer" }).click();
  await expect(page.getByRole("heading", { name: "Memory Explorer" })).toBeVisible();
});

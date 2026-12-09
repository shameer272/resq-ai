import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const SCREENSHOT_DIR = path.resolve(__dirname, "..", "..", "docs", "screenshots");

async function assertNoCriticalA11yViolations(page: Page, contextLabel: string) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .exclude(".leaflet-container")
    .analyze();

  const seriousOrCritical = results.violations.filter(
    (v) => v.impact === "critical" || v.impact === "serious"
  );

  expect(
    seriousOrCritical,
    `Critical/serious axe-core violations on ${contextLabel}: ${JSON.stringify(
      seriousOrCritical.map((v) => ({
        id: v.id,
        impact: v.impact,
        description: v.description,
        nodes: v.nodes.map((n) => n.html),
      })),
      null,
      2
    )}`
  ).toEqual([]);
}

async function signIn(page: Page, username: string, password: string) {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Operator Sign In" })).toBeVisible();
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign In to Command Center" }).click();
  await expect(page.getByRole("button", { name: "Sign Out" })).toBeVisible();
}

test.describe("RESQ AI End-to-End & Accessibility Verification", () => {
  test("All 3 roles, 3 scenarios, Commander workflow, inventory, delivery, reset, screenshots, and axe-core checks", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });

    // 1. Login page accessibility check & screenshot
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Operator Sign In" })).toBeVisible();
    await assertNoCriticalA11yViolations(page, "Login Screen");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01-login.png") });

    // 2. Observer read-only RBAC, identity, refresh persistence & logout check
    await signIn(page, "observer", "ResqObserver!2026");
    const identityBox = page.getByTestId("authenticated-user-identity");
    await expect(identityBox).toContainText("Liam Chen (Relief Observer)");
    await expect(identityBox).toContainText("@observer");
    await expect(page.getByText("Role: observer")).toBeVisible();
    await page.reload();
    await expect(identityBox).toContainText("Liam Chen (Relief Observer)");
    await expect(page.getByText("Role: observer")).toBeVisible();
    await expect(page.getByRole("button", { name: "Run Agent Orchestration" })).toBeDisabled();
    await page.getByRole("tab", { name: /Dispatches & Tracking/i }).click();
    await expect(
      page.getByRole("button", { name: /Approve & Reserve Stock/i }).first()
    ).toBeDisabled();
    await page.getByRole("button", { name: "Sign Out" }).click();
    await expect(page.getByRole("heading", { name: "Operator Sign In" })).toBeVisible();
    await expect(page.getByTestId("authenticated-user-identity")).toHaveCount(0);

    // 3. Operator RBAC restriction, identity, refresh persistence & logout check
    await signIn(page, "operator", "ResqOperator!2026");
    await expect(identityBox).toContainText("Maya Nair (Logistics Operator)");
    await expect(identityBox).toContainText("@operator");
    await expect(page.getByText("Role: operator")).toBeVisible();
    await page.reload();
    await expect(identityBox).toContainText("Maya Nair (Logistics Operator)");
    await expect(page.getByText("Role: operator")).toBeVisible();
    await expect(page.getByRole("button", { name: "Run Agent Orchestration" })).toBeEnabled();

    await page.getByRole("tab", { name: /Dispatches & Tracking/i }).click();
    await expect(
      page.getByText(/Only an Incident Commander can approve or reject pending dispatches/i)
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: /Approve & Reserve Stock/i }).first()
    ).toBeDisabled();

    await page.getByRole("button", { name: "Sign Out" }).click();
    await expect(page.getByRole("heading", { name: "Operator Sign In" })).toBeVisible();
    await expect(page.getByTestId("authenticated-user-identity")).toHaveCount(0);

    // 4. Commander login, identity, refresh persistence & Overview + Cyclone Kaveri screenshot
    await signIn(page, "commander", "ResqCommander!2026");
    await expect(identityBox).toContainText("Dr. Arjun Rao (Incident Commander)");
    await expect(identityBox).toContainText("@commander");
    await expect(page.getByText("Role: commander")).toBeVisible();
    await page.reload();
    await expect(identityBox).toContainText("Dr. Arjun Rao (Incident Commander)");
    await expect(page.getByText("Role: commander")).toBeVisible();
    await expect(page.getByText(/SIMULATED: Cyclone Kaveri/i)).toBeVisible();
    await assertNoCriticalA11yViolations(page, "Overview Tab");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02-overview-map.png") });

    // 5. Run Agent Orchestration & verify Agent Trace + Grounded Briefing + screenshot
    await page.getByRole("button", { name: "Run Agent Orchestration" }).click();
    await expect(page.getByRole("status")).toContainText(/Evaluated 6 simulated zones/i);

    await page.getByRole("tab", { name: /Agent Trace/i }).click();
    await expect(page.getByText("Step 3: SupplyAgent").first()).toBeVisible();
    await expect(page.getByText(/remaining_shortages_after_wave/i).first()).toBeVisible();
    await page
      .getByRole("button", { name: /Generate Grounded Briefing/i })
      .first()
      .click();
    await expect(page.getByText(/Evidence-Grounded Commander Briefing/i).first()).toBeVisible();
    await assertNoCriticalA11yViolations(page, "Agent Trace Tab");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "05-agent-trace-briefing.png") });

    // 6. Zones, Corridors & Inventory update (+500 restock) + screenshot
    await page.getByRole("tab", { name: /Zones, Corridors & Inventory/i }).click();
    await expect(page.getByText(/COR-BRIDGE-01/i)).toBeVisible();
    await assertNoCriticalA11yViolations(page, "Zones & Inventory Tab");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04-zones-inventory.png") });

    const restockBtn = page.getByRole("button", { name: "+500" }).first();
    await restockBtn.click();
    await expect(page.getByRole("status")).toContainText(/Depot inventory adjusted \(\+500\)/i);

    // 7. Dispatch Approval & full Delivery Lifecycle (APPROVED -> IN_TRANSIT -> DELIVERED) + screenshot
    await page.getByRole("tab", { name: /Dispatches & Tracking/i }).click();
    await assertNoCriticalA11yViolations(page, "Dispatches Tab");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03-dispatches-approval.png") });

    await page.getByRole("button", { name: /Pending Approval/i }).click();
    const pendingApprove = page
      .getByRole("button", { name: /Approve & Reserve Stock/i })
      .first();
    await expect(pendingApprove).toBeEnabled();
    await pendingApprove.click();
    await expect(page.getByRole("status")).toContainText(/APPROVED by commander/i);

    await page.getByRole("button", { name: /Active Tracking/i }).click();
    await page.getByRole("button", { name: "Mark In Transit" }).first().click();
    await expect(page.getByRole("status")).toContainText(/updated to IN_TRANSIT/i);

    await page.getByRole("button", { name: "Confirm Delivered" }).first().click();
    await expect(page.getByRole("status")).toContainText(/updated to DELIVERED/i);

    // 8. Audit History accessibility check
    await page.getByRole("tab", { name: /Audit History/i }).click();
    await expect(page.getByText("DELIVERY_STATUS_UPDATED").first()).toBeVisible();
    await assertNoCriticalA11yViolations(page, "Audit History Tab");

    // 9. Switch to Blocked Bridge Flood & Remote Medical Shortage, then reset to Cyclone Kaveri
    await page.getByRole("tab", { name: /Command Overview & Map/i }).click();
    const scenarioSelect = page.getByLabel("Select simulated disaster scenario");
    await scenarioSelect.selectOption("blocked_bridge_flood");
    await page.getByRole("button", { name: "Load / Reset Scenario" }).click();
    await expect(page.getByText(/SIMULATED: Blocked Bridge Flood Emergency/i)).toBeVisible();

    await scenarioSelect.selectOption("remote_medical_shortage");
    await page.getByRole("button", { name: "Load / Reset Scenario" }).click();
    await expect(page.getByText(/SIMULATED: Remote Village Medical Shortage/i)).toBeVisible();

    await scenarioSelect.selectOption("cyclone_kaveri");
    await page.getByRole("button", { name: "Load / Reset Scenario" }).click();
    await expect(page.getByText(/SIMULATED: Cyclone Kaveri/i)).toBeVisible();
  });
});

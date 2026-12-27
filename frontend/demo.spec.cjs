const { test, expect } = require("@playwright/test");
test("three sessions / secret / guess / restart", async ({ browser }) => {
  const pages = [];
  for (const [i, width] of [360, 768, 1440].entries()) {
    const page = await browser.newPage({ viewport: { width, height: 800 } });
    pages.push(page);
    await page.goto("http://127.0.0.1:8765");
    await page.getByRole("button").nth(i).click();
    await page.getByText("준비", { exact: true }).click();
  }
  const host = pages[0];
  for (const mode of ["score", "survival"]) {
    if (mode === "survival")
      for (const p of pages) await p.getByText("준비", { exact: true }).click();
    await host.getByLabel("모드").selectOption(mode);
    await expect(host.getByLabel("모드")).toHaveValue(mode);
    await host.getByLabel("라운드").selectOption("1");
    await expect(host.getByLabel("라운드")).toHaveValue("1");
    await host.getByLabel("시간").selectOption("60");
    await expect(host.getByLabel("시간")).toHaveValue("60");
    await host.getByText("시작", { exact: true }).click();
    await host.getByLabel("질문").fill("오늘은?");
    await expect(host.getByText("질문 확정")).toHaveCount(0);
    for (const [i, p] of pages.entries()) {
      await p.getByLabel("금칙어").fill(["치킨", "게임", "진짜"][i]);
      await p.getByRole("button", { name: "준비", exact: true }).click();
    }
    for (const p of pages) {
      await expect(p.locator(".mine strong")).toHaveText("???");
      await expect(p.getByLabel("추리")).toBeVisible({ timeout: 7000 });
      expect(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
    }
    await pages[2].reload();
    await pages[2].getByRole("button", { name: "민트" }).click();
    await expect(pages[2].locator(".mine strong")).toHaveText("???");
    const secret = await pages[1]
      .locator("article")
      .filter({ hasText: "보라" })
      .locator("strong")
      .innerText();
    await host.getByLabel("추리").fill(secret);
    await host.getByText("추리 (3)").click();
    await expect(host.getByText("추리 (2)")).toBeVisible();
    await host.reload();
    await host.getByRole("button", { name: "보라" }).click();
    await expect(host.getByText("추리 (2)")).toBeVisible();
    await expect(host.locator(".mine strong")).toHaveText("???");
    await expect(host.locator(".mine")).toContainText(
      mode === "score" ? "105 점" : "0 점",
    );
    await expect(
      pages[1].locator("article").filter({ hasText: "보라" }).locator("strong"),
    ).not.toHaveText(secret);
    if (process.env.FULL_ROUND) {
      test.setTimeout(210000);
      await expect(host.getByText("라운드 결과", { exact: false })).toBeVisible(
        { timeout: 70000 },
      );
      await expect(host.getByText("최종 결과", { exact: false })).toBeVisible({
        timeout: 18000,
      });
    } else await host.getByText("종료", { exact: true }).click();
    await host.getByText("재경기").click();
    await expect(host.getByText("준비", { exact: true })).toBeVisible();
  }
});

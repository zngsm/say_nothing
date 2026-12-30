const { test, expect } = require("@playwright/test");
for (const width of [390, 1366]) {
  test("Zasmine first screen " + width, async ({ page, request }) => {
    await page.setViewportSize({ width, height: 860 });
    await page.route("https://center.example/**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/api/me") return route.fulfill({ status: 401, body: "" });
      if (path === "/auth/discord/login")
        return route.fulfill({ body: "login" });
      return route.fulfill({
        response: await request.get("http://127.0.0.1:8765" + path),
      });
    });
    await page.goto("https://center.example/");
    await expect(page.locator(".catalog button")).toHaveCount(8);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    if (process.env.HUB_PREVIEW)
      await page.screenshot({
        path: "../.runtime/center-" + width + ".png",
        fullPage: true,
      });
    await page.getByRole("button", { name: /라이어 게임/ }).click();
    await expect(page).toHaveURL("https://center.example/auth/discord/login");
    expect(
      await page.evaluate(() => sessionStorage.getItem("zasmine.choice")),
    ).toBe("liar");
  });
}

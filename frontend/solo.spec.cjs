const { test, expect } = require("@playwright/test");
test("solo on loopback with virtual seats", async ({ page }) => {
  test.setTimeout(60000);
  await page.setViewportSize({ width: 390, height: 860 });
  await page.goto("http://127.0.0.1:8765/?solo=1");
  const snap = async (name) => {
    if (process.env.SOLO_PREVIEW)
      await page.screenshot({
        path: "../.runtime/solo-" + name + ".png",
        fullPage: true,
      });
  };
  await expect(page.locator(".catalog button")).toHaveCount(8);
  await snap("list");
  for (const [i, name] of [
    "라이어 게임",
    "지목 게임",
    "밸런스 게임",
    "팀 만들기",
    "사다리타기",
    "행운의 룰렛",
  ].entries()) {
    await page.locator(".catalog button").filter({ hasText: name }).click();
    await expect(page.locator(".members span")).toHaveCount(i === 0 ? 3 : 2);
    await expect(page.locator(".members")).toContainText("가상 A");
    if (i === 0) {
      await page.getByText("바보라이어", { exact: true }).click();
      await page.getByText("과일", { exact: true }).click();
    }
    await page.getByRole("button", { name: "시작", exact: true }).click();
    if (i < 3) await page.locator(".vote-list button").first().click();
    if (i === 0) {
      await page.locator(".last-guess,.outcome").first().waitFor();
      if (await page.getByLabel("시민 제시어").count()) {
        await page.getByLabel("시민 제시어").fill("모르겠어");
        await page.getByText("정답 제출").click();
      }
    }
    if (i === 1 || i === 2) {
      await page.getByText("다음 질문", { exact: true }).click();
      await expect(page.locator(".poll-progress")).toContainText("2 / 10");
      await page.getByText("여기까지 집계").click();
    }
    await expect(page.locator(".outcome")).toBeVisible();
    await page.getByText("← 체험 목록").click();
  }
  await page
    .locator(".catalog button")
    .filter({ hasText: "발음 게임" })
    .click();
  await page.getByText("시작", { exact: true }).click();
  const draw = page.getByText("카드 뽑기", { exact: true });
  await draw.click();
  await expect(page.locator(".reading-strip div")).toHaveCount(1);
  await page.getByText("통과 체험").click();
  await draw.click({ timeout: 10000 });
  await page.getByLabel("카드 사이에 넣기").selectOption("1");
  await expect(page.locator(".reading-strip div").nth(1)).toContainText("NEW");
  await expect(page.locator(".reading-strip div")).toHaveCount(3);
  await page.getByText("실패 체험").click();
  await expect(page.locator(".reading-strip div")).toHaveCount(0);
  await page.getByText("게임 종료", { exact: true }).click();
  await expect(page.locator(".outcome")).toContainText("벌점 1");
  await page.getByText("← 체험 목록").click();
  await page.getByLabel("가상 참가자 수").selectOption("3");
  await page
    .locator(".catalog button")
    .filter({ hasText: "금칙어 게임" })
    .click();
  await expect(page.locator("article")).toHaveCount(4);
  await page.getByText("준비", { exact: true }).click();
  await page.getByText("시작", { exact: true }).click();
  await page.getByText("랜덤 질문으로 시작").click();
  await page.getByLabel("금칙어").fill("사과");
  await page.getByText("준비", { exact: true }).click();
  await page.getByText("가상 A 적발 체험").click({ timeout: 7000 });
  await expect(page.locator(".hit-card")).toContainText("가상 A");
  await page.getByText("나 적발 체험").click();
  await expect(page.locator(".hit-card")).toHaveCount(2);
});

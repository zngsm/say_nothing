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
  await host.getByText("모드별 규칙 보기").click();
  await expect(host.locator(".rules-guide section")).toHaveCount(3);
  await expect(host.locator(".rules-guide [data-selected=true]")).toContainText(
    "서바이벌",
  );
  expect(
    await host.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  if (process.env.RULES_PREVIEW)
    await host.screenshot({
      path: "../.runtime/rules-mobile.png",
      fullPage: true,
    });
  await host.getByText("모드별 규칙 보기").click();
  for (const [from, to] of [
    [0, 1],
    [1, 0],
  ]) {
    pages[from].once("dialog", (dialog) => dialog.accept());
    await pages[from].getByLabel("방장 넘기기").selectOption(String(to + 1));
    await expect(pages[to].getByLabel("모드")).toBeVisible();
    await expect(pages[from].getByLabel("방장 넘기기")).toHaveCount(0);
  }
  for (const mode of ["score", "survival"]) {
    if (mode === "survival")
      for (const p of pages) await p.getByText("준비", { exact: true }).click();
    await host.getByLabel("모드").selectOption(mode);
    await expect(host.getByLabel("모드")).toHaveValue(mode);
    await expect(
      pages[1].locator(".rules-guide [data-selected=true]"),
    ).toContainText(mode === "score" ? "점수 경쟁" : "서바이벌");
    await host.getByLabel("라운드").selectOption("1");
    await expect(host.getByLabel("라운드")).toHaveValue("1");
    await host.getByLabel("시간").selectOption("60");
    await expect(host.getByLabel("시간")).toHaveValue("60");
    await host.getByText("시작", { exact: true }).click();
    await host.getByLabel("질문").fill("오늘은?");
    await expect(host.getByLabel("금칙어")).toHaveCount(0);
    await host.getByText("질문 공개", { exact: true }).click();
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
  await host.getByLabel("모드").selectOption("bet");
  await expect(host.getByLabel("라운드")).toHaveCount(0);
  for (const p of pages) await p.getByText("준비", { exact: true }).click();
  await host.getByText("시작", { exact: true }).click();
  for (const [i, action] of ["누적", "교체", "종료"].entries()) {
    await expect(host.getByLabel("금칙어")).toBeVisible();
    await expect(host.getByLabel("질문")).toHaveCount(0);
    if (i === 1) await expect(host.getByText(/유지할 단어/)).toBeVisible();
    for (const p of pages) await p.getByText("준비", { exact: true }).click();
    await expect(host.locator("time")).toHaveText("∞", { timeout: 7000 });
    await expect(host.getByLabel("추리")).toHaveCount(0);
    if (process.env.BET_PREVIEW)
      await host.screenshot({
        path: "../.runtime/bet-" + i + ".png",
        fullPage: true,
      });
    await host
      .getByText(i === 2 ? "종료 및 집계" : "다음 라운드 · " + action, {
        exact: true,
      })
      .click();
  }
  await expect(host.getByText("전원 100점 · 벌칙 없음")).toBeVisible();
  await expect(host.locator(".history")).toHaveCount(3);
  if (process.env.BET_PREVIEW)
    await host.screenshot({ path: "../.runtime/bet-end.png", fullPage: true });

  test.setTimeout(process.env.FULL_ROUND ? 280000 : 100000);
  const games = [
    "라이어 게임",
    "지목 게임",
    "밸런스 게임",
    "팀 만들기",
    "사다리타기",
    "행운의 룰렛",
  ];
  for (const [index, game] of games.entries()) {
    await host.getByText("다른 게임 선택", { exact: true }).click();
    await host.locator(".catalog button").filter({ hasText: game }).click();
    await expect(host.locator("h1")).toHaveText(game);
    await host.getByRole("button", { name: "시작", exact: true }).click();
    if (index < 3) {
      for (const p of pages)
        await p.locator(".vote-list button").first().click();
    }
    if (index === 0) {
      await host.locator(".last-guess,.outcome").first().waitFor();
      if (await host.locator(".last-guess").count()) {
        const liar = await Promise.any(
          pages.map(async (p) => {
            await p.getByLabel("시민 제시어").waitFor({ timeout: 3000 });
            return p;
          }),
        );
        await liar.getByLabel("시민 제시어").fill("모르겠어");
        await liar.getByText("정답 제출").click();
      }
    }
    if (index === 1 || index === 2) {
      await expect(host.getByText("다음 질문", { exact: true })).toBeVisible();
      await host.getByText("여기까지 집계").click();
    }
    await expect(host.locator(".outcome")).toBeVisible();
    if (process.env.HUB_PREVIEW)
      await host.screenshot({
        path: "../.runtime/game-" + index + ".png",
        fullPage: true,
      });
    expect(
      await host.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
  }
  await host.getByText("다른 게임 선택", { exact: true }).click();
  await host
    .locator(".catalog button")
    .filter({ hasText: "금칙어 게임" })
    .click();
  await expect(host.getByLabel("모드")).toBeVisible();
});

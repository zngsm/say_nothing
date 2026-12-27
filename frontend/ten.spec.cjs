const { test, expect } = require("@playwright/test");
for (const width of [360, 768, 1440]) {
  test("ten seats " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.route("https://cdn.discordapp.com/**", (route) =>
      route.fulfill({
        contentType: "image/svg+xml",
        body: '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><circle cx="32" cy="32" r="32" fill="purple"/></svg>',
      }),
    );
    await page.route("**/demo/session/*", (route) =>
      route.fulfill({ json: { room: "test" } }),
    );
    await page.routeWebSocket("**/ws/rooms/*", (socket) => {
      socket.send(
        JSON.stringify({
          type: "room.snapshot",
          room_id: "test",
          phase: "ROUND_PREPARING",
          game_id: "game",
          round_id: "round",
          host_id: "1",
          ordinal: 1,
          remaining: 30,
          settings: { mode: "score", total_rounds: 5, round_seconds: 180 },
          players: Array.from({ length: 10 }, (_, i) => ({
            avatar_url:
              i === 0
                ? "https://cdn.discordapp.com/embed/avatars/0.png"
                : undefined,
            name: "참가자이름이긴경우입니다" + i,
            id: String(i + 1),
            alive: true,
            score: 100,
            ready: false,
          })),
          me: { id: "1", target: "2" },
          ranks: {},
          hits: {},
          history: [],
        }),
      );
    });
    await page.goto("http://127.0.0.1:8765");
    await page.getByRole("button").first().click();
    await expect(page.locator("article")).toHaveCount(10);
    await expect
      .poll(() =>
        page.locator("article .avatar img").evaluate((img) => img.naturalWidth),
      )
      .toBe(64);
    await expect(page.locator("article .avatar").nth(1)).toHaveText("참");
    await expect(page.locator(".account .avatar img")).toBeVisible();
    expect(
      await page.evaluate(() => {
        const cards = [...document.querySelectorAll("article")].map((el) =>
          el.getBoundingClientRect(),
        );
        return cards.every(
          (a, i) =>
            a.left >= 0 &&
            a.right <= innerWidth &&
            cards
              .slice(i + 1)
              .every(
                (b) =>
                  a.right <= b.left ||
                  a.left >= b.right ||
                  a.bottom <= b.top ||
                  a.top >= b.bottom,
              ),
        );
      }),
    ).toBe(true);
    await page.getByLabel("금칙어").focus();
    await page.keyboard.press("Tab");
    await expect(
      page.getByRole("button", { name: "자동 생성", exact: true }),
    ).toBeFocused();
  });
}
test("two simultaneous hits remain visible on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.route("**/demo/session/*", (route) =>
    route.fulfill({ json: { room: "test" } }),
  );
  await page.routeWebSocket("**/ws/rooms/*", (socket) =>
    socket.send(
      JSON.stringify({
        type: "room.snapshot",
        room_id: "test",
        phase: "PLAYING",
        game_id: "game",
        round_id: "round",
        host_id: "1",
        ordinal: 1,
        remaining: 30,
        settings: { mode: "score", total_rounds: 5, round_seconds: 180 },
        players: ["1", "2"].map((id) => ({
          id,
          name: "P" + id,
          alive: true,
          score: 90,
        })),
        me: { id: "1", target: "2" },
        ranks: {},
        history: [],
        hits: {
          a: { player: "1", word: "Alpha", status: "active" },
          b: { player: "2", word: "Beta", status: "active" },
        },
      }),
    ),
  );
  await page.goto("http://127.0.0.1:8765");
  await page.getByRole("button").first().click();
  const rows = page.locator(".hit-row");
  await expect(rows).toHaveCount(2);
  await expect(rows.first()).toContainText("Beta");
  await expect(rows.last()).toContainText("Alpha");
  for (const row of await rows.all())
    await expect(row).toBeInViewport({ ratio: 1 });
  await expect(rows.getByRole("button")).toHaveCount(1);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});
test("host assigns by topic and confirms the question in one click", async ({
  page,
}) => {
  const sent = [];
  await page.setViewportSize({ width: 360, height: 800 });
  await page.route("**/demo/session/*", (route) =>
    route.fulfill({ json: { room: "quick" } }),
  );
  await page.routeWebSocket("**/ws/rooms/*", (socket) => {
    const choices = ["축구", "야구"];
    socket.onMessage((msg) => {
      const cmd = JSON.parse(msg);
      sent.push(cmd);
      if (cmd.type === "demo.word")
        socket.send(
          JSON.stringify({ type: "demo.word", value: choices.shift() }),
        );
    });
    socket.send(
      JSON.stringify({
        type: "room.snapshot",
        room_id: "quick",
        phase: "ROUND_PREPARING",
        game_id: "g",
        round_id: "r",
        host_id: "1",
        ordinal: 1,
        remaining: 30,
        settings: { mode: "score", total_rounds: 3, round_seconds: 60 },
        players: ["민수", "지수", "보라"].map((name, i) => ({
          id: String(i + 1),
          name,
          ready: i === 1,
          alive: true,
          score: 100,
        })),
        me: { id: "1", target: "2" },
        ranks: {},
        hits: {},
        history: [],
      }),
    );
  });
  await page.goto("http://127.0.0.1:8765");
  await page.getByRole("button").first().click();
  await expect(page.locator(".ready-summary")).toContainText("1/3");
  await expect(page.locator(".word-picks")).toHaveCount(0);
  await page.getByLabel("질문").fill("좋아하는 스포츠는?");
  const generate = page.getByRole("button", { name: "자동 생성", exact: true });
  const field = page.getByLabel("금칙어");
  await generate.click();
  await expect(field).toHaveValue("축구");
  await generate.click();
  await expect(field).toHaveValue("야구");
  await field.fill("보라");
  await expect
    .poll(() =>
      sent.some((m) => m.payload.word === "보라" && !m.payload.confirmed),
    )
    .toBe(true);
  expect(sent.some((m) => m.payload.confirmed)).toBe(false);

  await page.getByRole("button", { name: "준비", exact: true }).click();
  await expect
    .poll(() => sent.filter((m) => m.payload.confirmed).length)
    .toBe(1);
  expect(sent.at(-1).payload).toMatchObject({
    auto: false,
    word: "보라",
    confirmed: true,
    question: "좋아하는 스포츠는?",
  });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});

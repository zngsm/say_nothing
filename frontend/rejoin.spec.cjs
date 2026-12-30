const { test, expect } = require("@playwright/test");
test("private seat recovery on refresh and transient disconnect", async ({
  page,
}) => {
  let attempts = 0;
  let socket;
  const paths = [];
  await page.route("https://center.example/**", async (route) => {
    const u = new URL(route.request().url());
    if (u.pathname === "/api/me")
      return route.fulfill({
        json: { display_name: "테스트", csrf_token: "mock" },
      });
    if (u.pathname === "/api/playtest/join") {
      paths.push(u.search);
      attempts++;
      if (attempts === 2)
        return route.fulfill({ status: 429, json: { detail: "busy" } });
      return route.fulfill({ json: { room: "same" } });
    }
    return route.fulfill({
      path: require("node:path").join(
        process.env.TEST_DIST || require("node:path").join(__dirname, "dist"),
        u.pathname === "/" ? "index.html" : u.pathname,
      ),
    });
  });
  await page.routeWebSocket("**/ws/rooms/same", (ws) => {
    socket = ws;
    ws.send(
      JSON.stringify({
        type: "room.snapshot",
        room_id: "same",
        game_id: "g",
        round_id: "r",
        phase: "PARTY",
        remaining: 0,
        settings: { mode: "score" },
        players: [
          { id: "1", name: "나", score: 0 },
          { id: "2", name: "친구", score: 0 },
        ],
        me: { id: "1" },
        host_id: "2",
        party: {
          kind: "pick",
          number: 4,
          total: 10,
          topic: "같은 자리로 복귀했나요?",
          votes: 1,
          voted: true,
        },
      }),
    );
  });
  await page.goto("https://center.example/");
  const question = page.getByText("같은 자리로 복귀했나요?");
  await expect(question).toBeVisible();
  await socket.close({ code: 1012, reason: "retry" });
  await expect(question).toBeHidden();
  await expect(question).toBeVisible({ timeout: 8000 });
  await page.reload();
  await expect(question).toBeVisible();
  await expect(page.locator(".poll-progress")).toContainText("4 / 10");
  expect(paths).toEqual(Array(4).fill("?resume=1"));
});

test("mobile queue to the next question and host controls", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 780 });
  const offer = {
    game: "g",
    kind: "balance",
    title: "밸런스 게임",
    number: 7,
    total: 20,
    count: 5,
    mode: "survival",
    active: true,
  };
  let requested = false,
    promoted = false,
    command;
  await page.route("https://center.example/**", async (route) => {
    const u = new URL(route.request().url());
    if (u.pathname === "/api/me")
      return route.fulfill({
        json: { display_name: "테스트", csrf_token: "mock" },
      });
    if (u.pathname === "/api/playtest/join") {
      if (u.searchParams.get("queue") === "g") requested = true;
      if (promoted) return route.fulfill({ json: { room: "next" } });
      return route.fulfill({
        status: 409,
        json: {
          detail: "game_started",
          offer: { ...offer, queued: requested },
        },
      });
    }
    return route.fulfill({
      path: require("node:path").join(
        process.env.TEST_DIST || require("node:path").join(__dirname, "dist"),
        u.pathname === "/" ? "index.html" : u.pathname,
      ),
    });
  });
  await page.routeWebSocket("**/ws/rooms/next", (ws) => {
    ws.onMessage((msg) => {
      command = JSON.parse(msg);
    });
    ws.send(
      JSON.stringify({
        type: "room.snapshot",
        room_id: "next",
        game_id: "g",
        round_id: "r",
        phase: "PARTY",
        remaining: 0,
        settings: { mode: "survival" },
        players: [
          { id: "1", name: "나", score: 0 },
          { id: "2", name: "친구", score: 0 },
        ],
        queue: [{ id: "3", name: "후발", approved: false }],
        host_id: "1",
        me: { id: "1" },
        party: {
          kind: "balance",
          number: 8,
          total: 20,
          topic: "둘 중 하나",
          options: ["여름", "겨울"],
          votes: 0,
          voted: false,
        },
      }),
    );
  });
  await page.addInitScript(() =>
    sessionStorage.setItem("zasmine.choice", "balance"),
  );
  await page.goto("https://center.example/");
  await expect(page.getByText("7 / 20 문제")).toBeVisible();
  await page.getByRole("button", { name: "다음 질문부터 참여하기" }).click();
  await expect(page.getByText(/자동으로 참여해요/)).toBeVisible();
  promoted = true;
  await expect(page.locator(".poll-progress")).toContainText("8 / 20", {
    timeout: 6500,
  });
  await page.locator(".seat-controls summary").click();
  await page.getByRole("button", { name: "승인", exact: true }).click();
  await expect.poll(() => command?.type).toBe("roster.approve");
  expect(command.payload.player_id).toBe("3");
  await expect(page.getByRole("button", { name: "게임 나가기" })).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
});

test("external voice consent and shared GPU notice", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 780 });
  let command;
  await page.route("https://center.example/**", async (route) => {
    const u = new URL(route.request().url());
    if (u.pathname === "/api/me")
      return route.fulfill({
        json: { display_name: "테스트", csrf_token: "mock" },
      });
    if (u.pathname === "/api/playtest/join")
      return route.fulfill({ json: { room: "voice" } });
    return route.fulfill({
      path: require("node:path").join(
        process.env.TEST_DIST || require("node:path").join(__dirname, "dist"),
        u.pathname === "/" ? "index.html" : u.pathname,
      ),
    });
  });
  await page.routeWebSocket("**/ws/rooms/voice", (ws) => {
    ws.onMessage((msg) => {
      command = JSON.parse(msg);
    });
    ws.send(
      JSON.stringify({
        type: "room.snapshot",
        room_id: "voice",
        game_id: "g",
        round_id: null,
        phase: "WAITING",
        remaining: 0,
        cloud: true,
        voice_busy: true,
        voice: "idle",
        settings: { mode: "score" },
        players: [
          { id: "1", name: "나", score: 0 },
          { id: "2", name: "친구", score: 0 },
        ],
        host_id: "1",
        me: { id: "1" },
        party: { kind: "pronounce", stage: "waiting", cards: [] },
      }),
    );
  });
  await page.goto("https://center.example/");
  await expect(page.getByText(/다른 방에서 음성 게임/)).toBeVisible();
  const ready = page.getByRole("button", { name: "음성 인식에 동의하고 준비" });
  await expect(ready).toBeDisabled();
  await page.getByRole("checkbox", { name: /Modal/ }).check();
  await ready.click();
  await expect.poll(() => command?.payload.consent_cloud).toBe(true);
  expect(command.type).toBe("voice.consent");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
});

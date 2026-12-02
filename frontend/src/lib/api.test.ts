import { afterEach, describe, expect, it, vi } from "vitest";
import { changePassword, getAuthConfig, getRemoteProfile, loginWithPassword, registerWithPassword, saveRemoteProfile, updateAccount } from "./api";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("auth api helpers", () => {
  it("loads auth configuration", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ google_enabled: false, password_enabled: true }), { status: 200 })));
    await expect(getAuthConfig()).resolves.toEqual({ google_enabled: false, password_enabled: true });
  });

  it("logs in and registers with credentials and extracts backend error messages", async () => {
    const user = { id: "u1", username: "minhanh", email: null, name: "Minh Anh", avatar_url: null, has_password: true };
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ user }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ user }), { status: 201 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: { code: "invalid_credentials", message: "Tài khoản hoặc mật khẩu không đúng." } }), { status: 401 })));

    await expect(loginWithPassword({ account: "minhanh", password: "secret123" })).resolves.toEqual(user);
    await expect(registerWithPassword({ username: "minhanh", password: "secret123" })).resolves.toEqual(user);
    await expect(loginWithPassword({ account: "minhanh", password: "wrong" })).rejects.toThrow("Tài khoản hoặc mật khẩu không đúng.");
  });

  it("updates account and changes password", async () => {
    const updated = { id: "u1", username: "minhanh", email: "a@b.com", name: "Minh Anh", avatar_url: null, has_password: true };
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ user: updated }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ message: "Đã cập nhật mật khẩu.", user: updated }), { status: 200 })));

    await expect(updateAccount({ name: "Minh Anh", email: "a@b.com" })).resolves.toEqual(updated);
    await expect(changePassword({ current_password: "old", new_password: "newpassword" })).resolves.toEqual(updated);
  });

  it("reads and saves user profile on backend", async () => {
    const profile = {
      age: 28, gender: "Nữ", heightCm: 162, weightKg: 68, hometown: "Hà Nội",
      allergies: [], dislikes: [], preferences: [], notes: "",
      activityLevel: "light" as const, healthRestrictionStatus: "unknown" as const,
    };
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ completed: true, profile }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ completed: true, profile }), { status: 200 })));

    await expect(getRemoteProfile()).resolves.toEqual({ completed: true, profile });
    await expect(saveRemoteProfile(profile)).resolves.toEqual({ completed: true, profile });
  });
});

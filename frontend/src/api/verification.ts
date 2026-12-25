import api from "./client";

type VerificationResponse = {
  detail: string;
};

export async function verifyVerificationToken(
  token: string,
): Promise<VerificationResponse> {
  return api.post<VerificationResponse>("/api/users/verify", {
    body: { token },
  });
}

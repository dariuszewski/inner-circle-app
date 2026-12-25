import api from "./client";

type InvitationResponse = {
  invitation_token: string;
};

export async function createInvitation(
  collectionId: number | string,
  accessToken: string,
): Promise<string> {
  const data = await api.post<InvitationResponse>(
    `/api/collections/create-invitation/${collectionId}`,
    { token: accessToken },
  );
  return data.invitation_token;
}

export async function acceptInvitation(
  token: string,
  accessToken: string,
): Promise<void> {
  await api.put(
    `/api/collections/accept-invitation/${encodeURIComponent(token)}`,
    { token: accessToken },
  );
}

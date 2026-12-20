export type UserResponsePrivate = {
  username: string;
  id: number;
  email: string;
  is_verified: boolean;
  user_role: string;
  created_at: string;
  profile_image_url: string | null;
};

export type UserResponsePublic = {
  username: string;
  created_at: string;
  id: number;
  profile_image_url: string | null;
};

export type CollectionMember = {
  id: number;
  username: string;
  created_at: string;
  profile_image_url: string | null;
  user_role: string;
};

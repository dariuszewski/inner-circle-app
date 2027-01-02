import Avatar from "@mui/material/Avatar";
import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";

import ChatUserButton from "@/components/chat/ChatUserButton";
import { useProtectedMedia } from "@/hooks/useProtectedMedia";
import type { MediaRetrieve } from "@/types/collectionResponse";

type UploaderDetailsProps = {
  media: MediaRetrieve;
};

function UploaderDetails({ media }: UploaderDetailsProps) {
  const profileImageUrl = useProtectedMedia(
    media.uploaded_by?.profile_image_url,
  );
  const uploadedAt = new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(media.uploaded_at));

  return (
    <Box
      sx={{ display: "flex", alignItems: "center", gap: 1.5, maxWidth: "100%" }}
    >
      {media.uploaded_by && (
        <Avatar
          src={profileImageUrl ?? undefined}
          alt={media.uploaded_by.username}
          sx={{ width: 40, height: 40, flexShrink: 0 }}
        >
          {media.uploaded_by.username.slice(0, 1).toUpperCase()}
        </Avatar>
      )}
      <Box sx={{ minWidth: 0 }}>
        {media.uploaded_by && (
          <Typography variant="body2" noWrap>
            {media.uploaded_by.username}
          </Typography>
        )}
        <Typography variant="caption" color="grey.400" noWrap>
          Uploaded {uploadedAt}
        </Typography>
      </Box>
      {media.uploaded_by && <ChatUserButton user={media.uploaded_by} />}
    </Box>
  );
}

export default UploaderDetails;

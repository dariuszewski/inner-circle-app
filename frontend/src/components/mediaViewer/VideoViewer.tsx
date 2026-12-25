import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import Typography from "@mui/material/Typography";
import { useState } from "react";

import { useProtectedMediaState } from "../../hooks/useProtectedMedia";
import type { MediaRetrieve } from "../../types/collectionResponse";

type VideoViewerProps = {
  media: MediaRetrieve;
};

function VideoViewer({ media }: VideoViewerProps) {
  const {
    url: videoUrl,
    isLoading: videoLoading,
    hasError: fetchError,
  } = useProtectedMediaState(media.media_url);

  const [playbackError, setPlaybackError] = useState(false);

  const videoError = fetchError || playbackError;

  return (
    <>
      {videoError && (
        <Typography role="alert" color="common.white">
          Unable to load this video.
        </Typography>
      )}

      {!videoError && videoLoading && <CircularProgress color="inherit" />}

      {!videoError && !videoLoading && videoUrl && (
        <Box
          component="video"
          src={videoUrl}
          controls
          autoPlay
          playsInline
          aria-label={`Video ${media.id}`}
          onError={() => setPlaybackError(true)}
          sx={{
            maxWidth: "100%",
            maxHeight: "100%",
            minWidth: 0,
            minHeight: 0,
            borderRadius: { xs: 1, sm: 2 },
            boxShadow: "0 32px 100px rgba(0, 0, 0, 0.65)",
          }}
        />
      )}
    </>
  );
}

export default VideoViewer;

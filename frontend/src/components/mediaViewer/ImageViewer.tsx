import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import Typography from "@mui/material/Typography";

import { useProtectedMediaState } from "../../hooks/useProtectedMedia";
import type { MediaRetrieve } from "../../types/collectionResponse";

type ImageViewerProps = {
  media: MediaRetrieve;
};

function ImageViewer({ media }: ImageViewerProps) {
  const {
    url: imageUrl,
    isLoading: imageLoading,
    hasError: imageError,
  } = useProtectedMediaState(media.media_url);

  return (
    <>
      {imageError && (
        <Typography role="alert" color="common.white">
          Unable to load this image.
        </Typography>
      )}

      {!imageError && imageLoading && <CircularProgress color="inherit" />}

      {!imageError && !imageLoading && imageUrl && (
        <Box
          component="img"
          src={imageUrl}
          alt={`Collection media ${media.id}`}
          draggable={false}
          sx={{
            maxWidth: "100%",
            maxHeight: "100%",
            minWidth: 0,
            minHeight: 0,
            objectFit: "contain",
            borderRadius: { xs: 1, sm: 2 },
            boxShadow: "0 32px 100px rgba(0, 0, 0, 0.65)",
          }}
        />
      )}
    </>
  );
}

export default ImageViewer;

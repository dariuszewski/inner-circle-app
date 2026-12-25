import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import Typography from "@mui/material/Typography";

import { useProtectedMediaState } from "../../hooks/useProtectedMedia";
import type { MediaRetrieve } from "../../types/collectionResponse";

type DocumentViewerProps = {
  media: MediaRetrieve;
};

function DocumentViewer({ media }: DocumentViewerProps) {
  const {
    url: documentUrl,
    isLoading: documentLoading,
    hasError: documentError,
  } = useProtectedMediaState(media.media_url);

  return (
    <>
      {documentError && (
        <Typography role="alert" color="common.white">
          Unable to load this document.
        </Typography>
      )}

      {!documentError && documentLoading && (
        <CircularProgress color="inherit" />
      )}

      {!documentError && !documentLoading && documentUrl && (
        <Box
          component="iframe"
          src={`${documentUrl}#toolbar=0&navpanes=0`}
          title={`PDF ${media.id}`}
          aria-label={`PDF ${media.id}`}
          sx={{
            width: { xs: "100%", sm: "min(80%, 900px)" },
            height: "100%",
            minHeight: 0,
            border: 0,
            borderRadius: { xs: 1, sm: 2 },
            bgcolor: "common.white",
          }}
        />
      )}
    </>
  );
}

export default DocumentViewer;

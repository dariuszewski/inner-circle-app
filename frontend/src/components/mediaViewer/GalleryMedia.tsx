import Typography from "@mui/material/Typography";

import type { MediaRetrieve } from "../../types/collectionResponse";
import DocumentViewer from "./DocumentViewer";
import ImageViewer from "./ImageViewer";
import VideoViewer from "./VideoViewer";

type GalleryMediaProps = {
  media: MediaRetrieve;
};

function GalleryMedia({ media }: GalleryMediaProps) {
  const isVideo = media.media_type === "video";
  const isPdf = media.media_type === "pdf";
  const isImage = media.media_type === "image";

  const isSupported = isVideo || isPdf || isImage;

  return (
    <>
      {isVideo && <VideoViewer key={media.id} media={media} />}

      {isPdf && <DocumentViewer key={media.id} media={media} />}

      {isImage && <ImageViewer key={media.id} media={media} />}

      {!isSupported && (
        <Typography color="common.white">Unsupported media type.</Typography>
      )}
    </>
  );
}

export default GalleryMedia;

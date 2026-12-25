import { Box } from "@mui/material";

import AnimatedLogo from "./AnimatedLogo";

export default function LoadingScreen() {
  return (
    <Box
      sx={{
        minHeight: "100dvh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <AnimatedLogo />
    </Box>
  );
}

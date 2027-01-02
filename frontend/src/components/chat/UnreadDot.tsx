import Box from "@mui/material/Box";

export default function UnreadDot() {
  return (
    <Box
      role="img"
      aria-label="Unread messages"
      sx={{
        width: 10,
        height: 10,
        flexShrink: 0,
        ml: "auto",
        borderRadius: "50%",
        backgroundColor: "primary.main",
      }}
    />
  );
}

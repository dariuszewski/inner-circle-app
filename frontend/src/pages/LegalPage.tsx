import { Box, Divider, Link, Typography } from "@mui/material";
import type { ReactNode } from "react";
import { Link as RouterLink } from "react-router";

import AnimatedLogo from "../components/shared/AnimatedLogo";

// Replace with the operator's real contact address and legal identity before launch.
const CONTACT_EMAIL = "admin@ic.com";
const LAST_UPDATED = "November 2026";

type LegalSection = {
  title: string;
  content: ReactNode;
};

const sections: LegalSection[] = [
  {
    title: "About Inner Circle",
    content: (
      <>
        <p>
          Inner Circle is a private, invite-only app for sharing photos and
          videos with people you choose. Content is organised into collections,
          and a collection is visible only to its members. Nothing is public,
          and there is no public search or discovery.
        </p>
        <p>
          The service is operated from Poland by its owner (&quot;we&quot;), who
          is also the data controller. Contact:{" "}
          <Link href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</Link>.
        </p>
      </>
    ),
  },
  {
    title: "Data we process",
    content: (
      <>
        <ul>
          <li>
            <strong>Account:</strong> username, password (stored only as a
            hash), optional email address, account type, verification status,
            and creation date. If you register without an email, we create a
            placeholder address and the account is a time-limited demo account.
          </li>
          <li>
            <strong>Profile:</strong> an optional profile picture.
          </li>
          <li>
            <strong>Content:</strong> collections (name, description, cover),
            the photos and videos you upload (with type, size, duration, and
            upload time), image thumbnails, comments, and reactions.
          </li>
          <li>
            <strong>Membership:</strong> which collections you belong to, your
            role in each (contributor or moderator), and invitation links
            (stored hashed, with an expiry).
          </li>
          <li>
            <strong>Security tokens:</strong> hashed session, verification, and
            password-reset tokens.
          </li>
          <li>
            <strong>Server logs:</strong> time, HTTP method, requested path,
            response status, and a random request ID. The application does not
            log your IP address, but our hosting providers may log it as part of
            normal operation.
          </li>
          <li>
            <strong>Emails:</strong> we send service emails only (verification,
            password reset, email change, account deletion, and welcome
            messages). We do not send marketing.
          </li>
        </ul>
        <p>
          Uploaded files are stored as you upload them, so metadata embedded in
          them, such as capture time or GPS location, is preserved and may be
          visible to collection members who open or download the file. We do not
          intentionally collect special category data, but you decide what you
          upload.
        </p>
      </>
    ),
  },
  {
    title: "Who can see your data",
    content: (
      <>
        <p>
          Members of a collection can see its content, plus the username,
          profile picture, and collection role of the other members. Your data
          is not visible to people outside your collections.
        </p>
        <p>
          The operator can technically access stored data when needed to run,
          secure, and support the service, and to handle abuse reports.
        </p>
      </>
    ),
  },
  {
    title: "Why we process data and on what basis",
    content: (
      <ul>
        <li>
          <strong>Providing the service</strong> (account, collections, uploads,
          comments, reactions, service emails): necessary to perform our
          agreement with you (Art. 6(1)(b) GDPR).
        </li>
        <li>
          <strong>Security, abuse prevention, and troubleshooting</strong> (logs
          and security tokens): our legitimate interest in keeping the service
          safe and working (Art. 6(1)(f) GDPR).
        </li>
        <li>
          <strong>Legal claims and legal requests:</strong> our legal
          obligations and legitimate interests, where applicable.
        </li>
      </ul>
    ),
  },
  {
    title: "Cookies and browser storage",
    content: (
      <>
        <p>
          Inner Circle does not set cookies. It has no analytics, advertising,
          social media trackers, or third-party embedded content, and its fonts
          are served with the app itself.
        </p>
        <p>
          The app uses the following browser storage, which is strictly
          necessary:
        </p>
        <ul>
          <li>
            a session (refresh) token in local storage, which keeps you signed
            in until you log out or it expires after 7 days;
          </li>
          <li>
            the app&apos;s own files cached by its service worker, so the
            installed app loads quickly.
          </li>
        </ul>
        <p>
          Because this storage is required for the app to work, no cookie banner
          or consent is needed. If we add anything non-essential in the future,
          we will update this page and ask for consent first.
        </p>
      </>
    ),
  },
  {
    title: "Service providers and recipients",
    content: (
      <>
        <p>We use these types of providers, who process data on our behalf:</p>
        <ul>
          <li>application and database hosting (FastAPI Cloud);</li>
          <li>
            object storage for uploaded files and thumbnails (Neon, running on
            AWS);
          </li>
          <li>email delivery (Resend).</li>
        </ul>
        <p>
          We may disclose data where required by law or to protect the security
          of the service. We do not sell personal data.
        </p>
      </>
    ),
  },
  {
    title: "International transfers",
    content: (
      <p>
        Some providers process data outside the European Economic Area,
        including in the United States (uploaded files are stored in a US
        region). Where this happens, we rely on safeguards such as the EU-US
        Data Privacy Framework or Standard Contractual Clauses.
      </p>
    ),
  },
  {
    title: "How long we keep data",
    content: (
      <ul>
        <li>
          <strong>Account and content:</strong> until you or a moderator delete
          them, or you delete your account.
        </li>
        <li>
          <strong>Demo accounts:</strong> usable for 7 days. After that, access
          is blocked until you verify a real email address; you can still delete
          the account.
        </li>
        <li>
          <strong>Verification and reset links:</strong> expire after 24 hours.
        </li>
        <li>
          <strong>Session tokens:</strong> expire after 7 days.
        </li>
        <li>
          <strong>Server logs:</strong> kept in a small, automatically rotated
          log file, so older entries are overwritten.
        </li>
      </ul>
    ),
  },
  {
    title: "Your rights and deleting your account",
    content: (
      <>
        <p>
          You can manage most of your data in Settings: update your profile,
          change your email or password, and delete your account.
        </p>
        <p>
          Deleting your account removes your account, memberships, reactions,
          profile picture, and the files and thumbnails you uploaded.
          Collections where you were the last member are deleted. Comments you
          left on content that remains stay visible, but are no longer linked to
          you. For verified accounts, deletion is confirmed through a link sent
          to your email; demo accounts are deleted immediately.
        </p>
        <p>Under data protection law you may also have the right to:</p>
        <ul>
          <li>access your personal data and receive a copy;</li>
          <li>correct inaccurate data;</li>
          <li>delete your data;</li>
          <li>restrict processing;</li>
          <li>object to processing based on legitimate interests;</li>
          <li>data portability where applicable;</li>
          <li>lodge a complaint with a supervisory authority.</li>
        </ul>
        <p>
          To exercise these rights, write to{" "}
          <Link href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</Link>. In
          Poland, you can complain to the President of the Personal Data
          Protection Office (UODO).
        </p>
      </>
    ),
  },
  {
    title: "Age limit",
    content: (
      <p>
        Inner Circle is not intended for anyone under 16. We do not knowingly
        collect personal data from children under 16.
      </p>
    ),
  },
  {
    title: "Terms of use",
    content: (
      <>
        <p>
          By creating an account or using Inner Circle, you agree to these
          terms. If you do not agree, please do not use the service.
        </p>
        <ul>
          <li>
            <strong>Your account:</strong> provide accurate information, keep
            your password secret, and do not share your account. You are
            responsible for activity under it.
          </li>
          <li>
            <strong>Your content:</strong> you keep ownership of what you
            upload. You give us permission only to store, process, and display
            it to the people you share it with, so that the service can work.
            You must have the right to upload it, and the consent of people you
            share where the law requires it.
          </li>
          <li>
            <strong>Acceptable use:</strong> do not upload illegal, abusive, or
            infringing content, or malware, and do not try to access other
            people&apos;s collections or disrupt the service.
          </li>
          <li>
            <strong>Sharing:</strong> you control who you invite. Members can
            view and may copy what is shared in a collection, and we cannot
            prevent that.
          </li>
          <li>
            <strong>Limits:</strong> uploads are limited to 10 MB per file and 1
            GB of storage per user.
          </li>
          <li>
            <strong>Moderation:</strong> we or a collection moderator may remove
            content, and we may suspend or delete accounts that break these
            terms.
          </li>
          <li>
            <strong>Availability:</strong> the service is provided &quot;as
            is&quot;, without guarantee that it is always available or free of
            errors or data loss. Keep your own copies of anything important.
          </li>
          <li>
            <strong>Liability:</strong> to the extent allowed by law, we are not
            liable for indirect or consequential losses. Your mandatory consumer
            rights are not affected.
          </li>
          <li>
            <strong>Governing law:</strong> Polish law applies, without removing
            the protections you have as a consumer in your country of residence.
          </li>
        </ul>
      </>
    ),
  },
  {
    title: "Changes to this page",
    content: (
      <p>
        We may update this page when the service or the law changes. The latest
        version is always available here, and we will notify you in the app or
        by email about significant changes.
      </p>
    ),
  },
];

export default function LegalPage() {
  return (
    <Box
      sx={{
        textAlign: "left",
        "& p, & ul": { mt: 0, mb: 1.5 },
        "& li": { mb: 0.5 },
      }}
    >
      <Box sx={{ textAlign: "center" }}>
        <AnimatedLogo />
      </Box>
      <Typography variant="h5" component="h1" sx={{ mb: 0.5 }}>
        Privacy &amp; Terms
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        Last updated: {LAST_UPDATED}
      </Typography>

      {sections.map((section, index) => (
        <Box component="section" key={section.title}>
          {index > 0 && <Divider sx={{ my: 3 }} />}
          <Typography variant="h6" component="h2" sx={{ mb: 1.5 }}>
            {index + 1}. {section.title}
          </Typography>
          <Typography component="div" variant="body2">
            {section.content}
          </Typography>
        </Box>
      ))}

      <Typography variant="body2" sx={{ mt: 4, textAlign: "center" }}>
        <Link component={RouterLink} to="/">
          Back to Inner Circle
        </Link>
      </Typography>
    </Box>
  );
}

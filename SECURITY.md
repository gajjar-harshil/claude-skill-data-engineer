# Security policy

## Supported versions

Only the latest release receives security fixes.

## Report a problem

Please don't open a public issue. On GitHub, open this repository's **Security** tab and choose **Report a vulnerability**. If that button isn't there, open an issue that says only that you have a security report, without details, and the maintainer will arrange a private channel.

Include the version, the steps to reproduce it, and what an attacker could do. Remove real credentials and data. This project is maintained in spare time, so there is no guaranteed response time.

## What counts

- A way past the guard hook using a command or SQL it is meant to recognise
- A script that exposes credentials or personal data, changes data it should only read, or runs content from the files it examines
- A problem in the installer or plugin files

The guard hook is a safety net, not a security boundary. It can't see SQL that a program builds while running. That limit is known and documented, so protect production with database roles that can't write to it.

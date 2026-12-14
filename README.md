# Clinic Daily Token Web App

Fast, reliable, mobile-first Progressive Web App (PWA) for managing a strict **1–25 daily token limit** at a medical clinic. Works identically on **iPhone (iOS Safari)**, **Android (Chrome)**, and desktop browsers with zero external dependencies.

## Features
- **Strict 25 Tokens / Day**: SQLite WAL mode + `BEGIN IMMEDIATE` transactions + database `CHECK (token_number <= 25)` constraints guarantee no more than 25 tokens can ever be issued per day, even under simultaneous bookings.
- **Automatic "Tokens Completed" State**: Once token #25 is taken, booking closes automatically and displays *"Tokens Completed"* (with an option to book for **Tomorrow** if tomorrow still has slots).
- **Today & Tomorrow Booking**: Patients can book for Today or Tomorrow (each strictly capped at 25), and cannot hoard multiple tokens from the same mobile number on the same day.
- **Bilingual (English / മലയാളം)**: Instant language switcher for patients.
- **Live "Now Serving" Counter & Digital Pass**: Patients see which token is currently with the doctor, get a 4-character verification code, and can check their token anytime by mobile number.
- **Protected Staff / Admin Portal (`/admin`)**:
  - Default login: username `admin`, password `clinic2026` (change inside Settings immediately after first login, or set `CLINIC_ADMIN_USER` and `CLINIC_ADMIN_PASS` environment variables).
  - View all booked patients for Today, Tomorrow, or past dates.
  - One-tap **Call / Serve**, **Mark Done**, **No-Show**, Walk-in token assist, CSV export, Pause/Resume booking, and Clinic info settings.

## Run Locally
```bash
python3 app.py
```
Then open:
- Patient App: `http://localhost:8080/`
- Staff Admin: `http://localhost:8080/admin`

## Deploy Online (So Patients Access from Any Phone)
Deploy directly with Docker (`Dockerfile` included) or on Render/Railway/Fly.io/any VPS with persistent storage mounted at `/data` (`CLINIC_DATA_DIR=/data`).

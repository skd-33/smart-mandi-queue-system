"""Tiny gettext-style translation (English <-> Kannada).

The English text itself is the key. If a text has no Kannada entry the English is shown, so a missing
translation never breaks a page (tests/test_i18n.py fails if any text used by the app is missing).
<z> in a translation is a zero-width non-joiner (needed for a few Kannada conjuncts).
"""
import re

from flask import request

LANGS = {"en": "English", "kn": "ಕನ್ನಡ"}
DEFAULT = "en"

_KN = {
    # ---- layout / navigation
    "Smart Mandi": "ಸ್ಮಾರ್ಟ್ ಮಂಡಿ",
    "(prototype)": "(ಮಾದರಿ)",
    "Dashboard": "ಮುಖಪುಟ",
    "Slots": "ಸ್ಲಾಟ್<z>ಗಳು",
    "My bookings": "ನನ್ನ ಬುಕಿಂಗ್<z>ಗಳು",
    "Book a slot": "ಸ್ಲಾಟ್ ಬುಕ್ ಮಾಡಿ",
    "＋ Book a slot": "＋ ಸ್ಲಾಟ್ ಬುಕ್ ಮಾಡಿ",
    "Log out": "ಲಾಗ್ ಔಟ್",
    # ---- login / register
    "Log in": "ಲಾಗಿನ್ ಮಾಡಿ",
    "Mobile number": "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ",
    "Password": "ಪಾಸ್<z>ವರ್ಡ್",
    "New farmer?": "ಹೊಸ ರೈತರೇ?",
    "Register here": "ಇಲ್ಲಿ ನೋಂದಾಯಿಸಿ",
    "Demo accounts": "ಡೆಮೊ ಖಾತೆಗಳು",
    "(seed data)": "(ಮಾದರಿ ಡೇಟಾ)",
    "Admin": "ಆಡಳಿತಾಧಿಕಾರಿ",
    "Farmer": "ರೈತ",
    "Mandi owner": "ಮಂಡಿ ಮಾಲೀಕರು",
    "Farmer login": "ರೈತರ ಲಾಗಿನ್",
    "Mandi owner login": "ಮಂಡಿ ಮಾಲೀಕರ ಲಾಗಿನ್",
    "Already registered?": "ಈಗಾಗಲೇ ನೋಂದಾಯಿಸಿದ್ದೀರಾ?",
    "Hide": "ಮರೆಮಾಡಿ",
    "Choose a date": "ದಿನಾಂಕ ಆಯ್ಕೆಮಾಡಿ",
    "{left} places left": "{left} ಸ್ಥಳಗಳು ಉಳಿದಿವೆ",
    "Full": "ತುಂಬಿದೆ",
    "No dates are open yet. Please check again later.":
        "ಇನ್ನೂ ಯಾವುದೇ ದಿನಾಂಕ ತೆರೆದಿಲ್ಲ. ದಯವಿಟ್ಟು ನಂತರ ಮತ್ತೊಮ್ಮೆ ನೋಡಿ.",
    "Get my token": "ನನ್ನ ಟೋಕನ್ ಪಡೆಯಿರಿ",
    "Farmers booked": "ಬುಕ್ ಮಾಡಿದ ರೈತರು",
    "{n} booked": "{n} ಬುಕ್ ಆಗಿವೆ",
    "Nobody has booked this slot yet.": "ಈ ಸ್ಲಾಟ್ ಅನ್ನು ಇನ್ನೂ ಯಾರೂ ಬುಕ್ ಮಾಡಿಲ್ಲ.",
    "This is a mandi owner account. Please use the Mandi owner login.":
        "ಇದು ಮಂಡಿ ಮಾಲೀಕರ ಖಾತೆ. ದಯವಿಟ್ಟು ಮಂಡಿ ಮಾಲೀಕರ ಲಾಗಿನ್ ಬಳಸಿ.",
    "This is a farmer account. Please use the Farmer login.":
        "ಇದು ರೈತರ ಖಾತೆ. ದಯವಿಟ್ಟು ರೈತರ ಲಾಗಿನ್ ಬಳಸಿ.",
    "Farmer registration": "ರೈತರ ನೋಂದಣಿ",
    "Your name": "ನಿಮ್ಮ ಹೆಸರು",
    "Password (6+ characters)": "ಪಾಸ್<z>ವರ್ಡ್ (ಕನಿಷ್ಠ 6 ಅಕ್ಷರಗಳು)",
    "We do not ask for Aadhaar, bank details or any other ID.":
        "ನಾವು ಆಧಾರ್, ಬ್ಯಾಂಕ್ ವಿವರಗಳು ಅಥವಾ ಬೇರೆ ಯಾವುದೇ ಗುರುತಿನ ಚೀಟಿಯನ್ನು ಕೇಳುವುದಿಲ್ಲ.",
    "Register": "ನೋಂದಾಯಿಸಿ",
    # ---- farmer pages
    "Your place in the queue": "ಸರದಿಯಲ್ಲಿ ನಿಮ್ಮ ಸ್ಥಾನ",
    "Payment:": "ಪಾವತಿ:",
    "View status": "ಸ್ಥಿತಿ ನೋಡಿ",
    "You have no active booking.": "ನಿಮಗೆ ಯಾವುದೇ ಸಕ್ರಿಯ ಬುಕಿಂಗ್ ಇಲ್ಲ.",
    "Updates": "ಇತ್ತೀಚಿನ ಮಾಹಿತಿ",
    "Earlier": "ಹಿಂದಿನವು",
    "details": "ವಿವರಗಳು",
    "{crop}, about {qty} {unit}": "{crop}, ಸುಮಾರು {qty} {unit}",
    "Crop": "ಬೆಳೆ",
    "Select crop": "ಬೆಳೆ ಆಯ್ಕೆಮಾಡಿ",
    "Approximate quantity (kg)": "ಅಂದಾಜು ಪ್ರಮಾಣ (ಕೆ.ಜಿ.)",
    "Choose a time slot": "ಸಮಯದ ಸ್ಲಾಟ್ ಆಯ್ಕೆಮಾಡಿ",
    "{left} of {cap} places left": "{cap} ಸ್ಥಳಗಳಲ್ಲಿ {left} ಉಳಿದಿವೆ",
    "you already booked this": "ನೀವು ಇದನ್ನು ಈಗಾಗಲೇ ಬುಕ್ ಮಾಡಿದ್ದೀರಿ",
    "No slots are open yet. Please check again later.":
        "ಇನ್ನೂ ಯಾವುದೇ ಸ್ಲಾಟ್ ತೆರೆದಿಲ್ಲ. ದಯವಿಟ್ಟು ನಂತರ ಮತ್ತೊಮ್ಮೆ ನೋಡಿ.",
    "Book this slot": "ಈ ಸ್ಲಾಟ್ ಬುಕ್ ಮಾಡಿ",
    "Booking status": "ಬುಕಿಂಗ್ ಸ್ಥಿತಿ",
    "Information only. The centre decides the final order.":
        "ಇದು ಮಾಹಿತಿಗಾಗಿ ಮಾತ್ರ. ಅಂತಿಮ ಕ್ರಮವನ್ನು ಕೇಂದ್ರವೇ ನಿರ್ಧರಿಸುತ್ತದೆ.",
    "This booking ended: {label}.": "ಈ ಬುಕಿಂಗ್ ಮುಕ್ತಾಯವಾಗಿದೆ: {label}.",
    "Progress": "ಪ್ರಗತಿ",
    "Your crop is on hold. Please ask the centre staff.":
        "ನಿಮ್ಮ ಬೆಳೆಯನ್ನು ತಡೆಹಿಡಿಯಲಾಗಿದೆ. ದಯವಿಟ್ಟು ಕೇಂದ್ರದ ಸಿಬ್ಬಂದಿಯನ್ನು ಕೇಳಿ.",
    "Payment status": "ಪಾವತಿ ಸ್ಥಿತಿ",
    "This shows the centre's record only. This app does not send or receive money.":
        "ಇದು ಕೇಂದ್ರದ ದಾಖಲೆಯನ್ನು ಮಾತ್ರ ತೋರಿಸುತ್ತದೆ. ಈ ಆ್ಯಪ್ ಹಣವನ್ನು ಕಳುಹಿಸುವುದಿಲ್ಲ ಅಥವಾ ಸ್ವೀಕರಿಸುವುದಿಲ್ಲ.",
    "Cancel booking": "ಬುಕಿಂಗ್ ರದ್ದುಮಾಡಿ",
    "Cancel this booking?": "ಈ ಬುಕಿಂಗ್ ಅನ್ನು ರದ್ದುಮಾಡಬೇಕೇ?",
    "History": "ಇತಿಹಾಸ",
    "declared {qty} {unit}": "ತಿಳಿಸಿದ್ದು {qty} {unit}",
    "measured": "ತೂಕ ಮಾಡಿದ್ದು",
    # ---- admin pages
    "Date": "ದಿನಾಂಕ",
    "Show": "ತೋರಿಸಿ",
    "{taken} / {cap} booked": "{taken} / {cap} ಬುಕ್ ಆಗಿವೆ",
    "No slots on this date.": "ಈ ದಿನಾಂಕದಂದು ಯಾವುದೇ ಸ್ಲಾಟ್ ಇಲ್ಲ.",
    "Create slots": "ಸ್ಲಾಟ್<z>ಗಳನ್ನು ರಚಿಸಿ",
    "Queue (check-in order)": "ಸರದಿ (ಚೆಕ್-ಇನ್ ಕ್ರಮದಲ್ಲಿ)",
    "Now at weighing:": "ಈಗ ತೂಕದಲ್ಲಿ:",
    "Start weighing": "ತೂಕ ಪ್ರಾರಂಭಿಸಿ",
    "Nobody is waiting.": "ಯಾರೂ ಕಾಯುತ್ತಿಲ್ಲ.",
    "All bookings": "ಎಲ್ಲಾ ಬುಕಿಂಗ್<z>ಗಳು",
    "Token": "ಟೋಕನ್",
    "Slot": "ಸ್ಲಾಟ್",
    "Status": "ಸ್ಥಿತಿ",
    "Payment": "ಪಾವತಿ",
    "Next": "ಮುಂದಿನದು",
    "Confirm": "ದೃಢೀಕರಿಸಿ",
    "Check in": "ಚೆಕ್-ಇನ್ ಮಾಡಿ",
    "Open": "ತೆರೆಯಿರಿ",
    "No bookings for this date.": "ಈ ದಿನಾಂಕಕ್ಕೆ ಯಾವುದೇ ಬುಕಿಂಗ್ ಇಲ್ಲ.",
    "Start": "ಪ್ರಾರಂಭ",
    "End": "ಮುಕ್ತಾಯ",
    "Capacity": "ಸಾಮರ್ಥ್ಯ",
    "Create slot": "ಸ್ಲಾಟ್ ರಚಿಸಿ",
    "Time": "ಸಮಯ",
    "Booked / capacity": "ಬುಕ್ ಆದವು / ಸಾಮರ್ಥ್ಯ",
    "← Back to dashboard": "← ಮುಖಪುಟಕ್ಕೆ ಹಿಂತಿರುಗಿ",
    "Queue position": "ಸರದಿ ಸ್ಥಾನ",
    "Actions": "ಕ್ರಮಗಳು",
    "Mark missed": "ಬರಲಿಲ್ಲ ಎಂದು ಗುರುತಿಸಿ",
    "Put on hold": "ತಡೆಹಿಡಿಯಿರಿ",
    "Resume weighing": "ತೂಕ ಮುಂದುವರಿಸಿ",
    "Reject crop": "ಬೆಳೆ ತಿರಸ್ಕರಿಸಿ",
    "Cancel": "ರದ್ದುಮಾಡಿ",
    "No further status changes.": "ಇನ್ನು ಯಾವುದೇ ಸ್ಥಿತಿ ಬದಲಾವಣೆ ಇಲ್ಲ.",
    "Weighing": "ತೂಕ",
    "Measured quantity ({unit})": "ತೂಕ ಮಾಡಿದ ಪ್ರಮಾಣ ({unit})",
    "Save quantity": "ಪ್ರಮಾಣ ಉಳಿಸಿ",
    "Complete procurement": "ಖರೀದಿ ಪೂರ್ಣಗೊಳಿಸಿ",
    "(record only, no money moves)": "(ದಾಖಲೆ ಮಾತ್ರ, ಹಣ ವರ್ಗಾವಣೆ ಇಲ್ಲ)",
    "Update payment status": "ಪಾವತಿ ಸ್ಥಿತಿ ಬದಲಿಸಿ",
    "Can move past Pending only after procurement is completed.":
        "ಖರೀದಿ ಪೂರ್ಣಗೊಂಡ ನಂತರವೇ 'ಬಾಕಿ' ಸ್ಥಿತಿಯನ್ನು ಮುಂದಕ್ಕೆ ಬದಲಿಸಬಹುದು.",
    "Status history": "ಸ್ಥಿತಿ ಇತಿಹಾಸ",
    "When": "ಯಾವಾಗ",
    "From": "ಇಂದ",
    "To": "ಗೆ",
    "By": "ಮಾಡಿದವರು",
    "Measured:": "ತೂಕ ಮಾಡಿದ್ದು:",
    # ---- status labels (services/status.py LABELS)
    "Slot Booked": "ಸ್ಲಾಟ್ ಬುಕ್ ಆಗಿದೆ",
    "Confirmed": "ದೃಢೀಕರಿಸಲಾಗಿದೆ",
    "Farmer Arrived": "ರೈತ ಬಂದಿದ್ದಾರೆ",
    "Waiting in Queue": "ಸರದಿಯಲ್ಲಿ ಕಾಯುತ್ತಿದ್ದಾರೆ",
    "Weighing / Inspection": "ತೂಕ / ಪರಿಶೀಲನೆ",
    "Procurement Completed": "ಖರೀದಿ ಪೂರ್ಣಗೊಂಡಿದೆ",
    "On Hold": "ತಡೆಹಿಡಿಯಲಾಗಿದೆ",
    "Cancelled": "ರದ್ದಾಗಿದೆ",
    "Missed Appointment": "ನಿಗದಿತ ಸಮಯಕ್ಕೆ ಬರಲಿಲ್ಲ",
    "Rejected": "ತಿರಸ್ಕರಿಸಲಾಗಿದೆ",
    # ---- payment statuses
    "Pending": "ಬಾಕಿ ಇದೆ",
    "Processing": "ಪ್ರಕ್ರಿಯೆಯಲ್ಲಿದೆ",
    "Completed": "ಪೂರ್ಣಗೊಂಡಿದೆ",
    # ---- crops and units
    "Wheat": "ಗೋಧಿ",
    "Paddy (rice)": "ಭತ್ತ (ಅಕ್ಕಿ)",
    "Maize": "ಮೆಕ್ಕೆಜೋಳ",
    "Ragi": "ರಾಗಿ",
    "Jowar": "ಜೋಳ",
    "Tur (pigeon pea)": "ತೊಗರಿ",
    "Groundnut": "ಕಡಲೆಕಾಯಿ",
    "Other": "ಇತರೆ",
    "kg": "ಕೆ.ಜಿ.",
    # ---- messages shown after an action (flash)
    "Enter your name.": "ನಿಮ್ಮ ಹೆಸರನ್ನು ನಮೂದಿಸಿ.",
    "Enter a valid 10-digit mobile number.": "ಸರಿಯಾದ 10 ಅಂಕಿಗಳ ಮೊಬೈಲ್ ಸಂಖ್ಯೆಯನ್ನು ನಮೂದಿಸಿ.",
    "Password must have at least 6 characters.": "ಪಾಸ್<z>ವರ್ಡ್ ಕನಿಷ್ಠ 6 ಅಕ್ಷರಗಳನ್ನು ಹೊಂದಿರಬೇಕು.",
    "This mobile number is already registered.": "ಈ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಈಗಾಗಲೇ ನೋಂದಾಯಿತವಾಗಿದೆ.",
    "Registered. Please log in.": "ನೋಂದಣಿ ಆಯಿತು. ದಯವಿಟ್ಟು ಲಾಗಿನ್ ಮಾಡಿ.",
    "Wrong mobile number or password.": "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಅಥವಾ ಪಾಸ್<z>ವರ್ಡ್ ತಪ್ಪಾಗಿದೆ.",
    "Slot booked. Keep your token number.": "ಸ್ಲಾಟ್ ಬುಕ್ ಆಯಿತು. ನಿಮ್ಮ ಟೋಕನ್ ಸಂಖ್ಯೆಯನ್ನು ಇಟ್ಟುಕೊಳ್ಳಿ.",
    "Booking cancelled.": "ಬುಕಿಂಗ್ ರದ್ದಾಯಿತು.",
    "Slot created.": "ಸ್ಲಾಟ್ ರಚಿಸಲಾಗಿದೆ.",
    "Updated.": "ಬದಲಾವಣೆ ಉಳಿಸಲಾಗಿದೆ.",
    "Unknown action.": "ಗೊತ್ತಿಲ್ಲದ ಕ್ರಮ.",
    "Your session changed (for example you logged in or out in another tab). Nothing was saved - please try again.":
        "ನಿಮ್ಮ ಸೆಷನ್ ಬದಲಾಗಿದೆ (ಉದಾಹರಣೆಗೆ, ಬೇರೆ ಟ್ಯಾಬ್‌ನಲ್ಲಿ ಲಾಗಿನ್ ಅಥವಾ ಲಾಗ್ ಔಟ್ ಮಾಡಿದ್ದೀರಿ). ಏನನ್ನೂ ಉಳಿಸಿಲ್ಲ - ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    # ---- business-rule errors (services)
    "Capacity must be a whole number.": "ಸಾಮರ್ಥ್ಯ ಪೂರ್ಣಾಂಕವಾಗಿರಬೇಕು.",
    "Capacity must be between 1 and 500.": "ಸಾಮರ್ಥ್ಯ 1 ರಿಂದ 500 ರ ನಡುವೆ ಇರಬೇಕು.",
    "Enter a valid date and start/end times.": "ಸರಿಯಾದ ದಿನಾಂಕ ಮತ್ತು ಪ್ರಾರಂಭ/ಮುಕ್ತಾಯ ಸಮಯವನ್ನು ನಮೂದಿಸಿ.",
    "Enter a date and a start time earlier than the end time.":
        "ದಿನಾಂಕ ಮತ್ತು ಮುಕ್ತಾಯ ಸಮಯಕ್ಕಿಂತ ಮೊದಲಿನ ಪ್ರಾರಂಭ ಸಮಯವನ್ನು ನಮೂದಿಸಿ.",
    "The slot date cannot be in the past.": "ಸ್ಲಾಟ್ ದಿನಾಂಕ ಹಿಂದಿನದಾಗಿರಬಾರದು.",
    "Slots can be created up to 90 days ahead.": "ಸ್ಲಾಟ್<z>ಗಳನ್ನು ಗರಿಷ್ಠ 90 ದಿನ ಮುಂಚಿತವಾಗಿ ರಚಿಸಬಹುದು.",
    "That time has already passed today.": "ಆ ಸಮಯ ಇಂದು ಈಗಾಗಲೇ ಮುಗಿದಿದೆ.",
    "A slot already starts at that time on that date.":
        "ಆ ದಿನಾಂಕದಂದು ಆ ಸಮಯಕ್ಕೆ ಈಗಾಗಲೇ ಒಂದು ಸ್ಲಾಟ್ ಪ್ರಾರಂಭವಾಗುತ್ತದೆ.",
    "Select a crop.": "ಬೆಳೆ ಆಯ್ಕೆಮಾಡಿ.",
    "Select a crop from the list.": "ಪಟ್ಟಿಯಿಂದ ಬೆಳೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
    "{label} must be a number.": "{label} ಸಂಖ್ಯೆಯಾಗಿರಬೇಕು.",
    "{label} must be greater than zero and at most 100000.":
        "{label} ಸೊನ್ನೆಗಿಂತ ಹೆಚ್ಚು ಮತ್ತು ಗರಿಷ್ಠ 100000 ಇರಬೇಕು.",
    "Approximate quantity": "ಅಂದಾಜು ಪ್ರಮಾಣ",
    "Measured quantity": "ತೂಕ ಮಾಡಿದ ಪ್ರಮಾಣ",
    "Quantity": "ಪ್ರಮಾಣ",
    "Slot not found.": "ಸ್ಲಾಟ್ ಸಿಗಲಿಲ್ಲ.",
    "This slot has already ended.": "ಈ ಸ್ಲಾಟ್ ಈಗಾಗಲೇ ಮುಗಿದಿದೆ.",
    "You already have a booking for this slot.": "ಈ ಸ್ಲಾಟ್<z>ಗೆ ನೀವು ಈಗಾಗಲೇ ಬುಕಿಂಗ್ ಮಾಡಿದ್ದೀರಿ.",
    "This slot is full. Please choose another slot.": "ಈ ಸ್ಲಾಟ್ ತುಂಬಿದೆ. ದಯವಿಟ್ಟು ಬೇರೆ ಸ್ಲಾಟ್ ಆಯ್ಕೆಮಾಡಿ.",
    "You already have a booking for this slot, or it was just taken. Please try again.":
        "ಈ ಸ್ಲಾಟ್<z>ಗೆ ನೀವು ಈಗಾಗಲೇ ಬುಕಿಂಗ್ ಮಾಡಿದ್ದೀರಿ, ಅಥವಾ ಅದು ಈಗಷ್ಟೇ ಭರ್ತಿಯಾಗಿದೆ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    "Only the centre administrator can update payment status.":
        "ಕೇಂದ್ರದ ಆಡಳಿತಾಧಿಕಾರಿ ಮಾತ್ರ ಪಾವತಿ ಸ್ಥಿತಿಯನ್ನು ಬದಲಿಸಬಹುದು.",
    "Invalid payment status.": "ಅಮಾನ್ಯ ಪಾವತಿ ಸ್ಥಿತಿ.",
    "Booking not found.": "ಬುಕಿಂಗ್ ಸಿಗಲಿಲ್ಲ.",
    "Payment can move past 'Pending' only after procurement is completed.":
        "ಖರೀದಿ ಪೂರ್ಣಗೊಂಡ ನಂತರವೇ ಪಾವತಿಯನ್ನು 'ಬಾಕಿ' ಸ್ಥಿತಿಯಿಂದ ಮುಂದಕ್ಕೆ ಬದಲಿಸಬಹುದು.",
    "Cannot change status from '{old}' to '{new}'.": "'{old}' ಸ್ಥಿತಿಯಿಂದ '{new}' ಸ್ಥಿತಿಗೆ ಬದಲಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ.",
    "This is not your booking.": "ಇದು ನಿಮ್ಮ ಬುಕಿಂಗ್ ಅಲ್ಲ.",
    "You can only cancel a booking before you arrive.": "ನೀವು ಬರುವ ಮೊದಲು ಮಾತ್ರ ಬುಕಿಂಗ್ ರದ್ದುಮಾಡಬಹುದು.",
    "Not allowed.": "ಅನುಮತಿ ಇಲ್ಲ.",
    "Only the centre administrator can check farmers in.":
        "ಕೇಂದ್ರದ ಆಡಳಿತಾಧಿಕಾರಿ ಮಾತ್ರ ರೈತರನ್ನು ಚೆಕ್-ಇನ್ ಮಾಡಬಹುದು.",
    "Check-in is possible only on the slot's date.": "ಚೆಕ್-ಇನ್ ಸ್ಲಾಟ್<z>ನ ದಿನಾಂಕದಂದು ಮಾತ್ರ ಸಾಧ್ಯ.",
    "Only the centre administrator can record quantities.":
        "ಕೇಂದ್ರದ ಆಡಳಿತಾಧಿಕಾರಿ ಮಾತ್ರ ಪ್ರಮಾಣವನ್ನು ದಾಖಲಿಸಬಹುದು.",
    "Quantity can be recorded only while weighing.": "ತೂಕ ಮಾಡುವಾಗ ಮಾತ್ರ ಪ್ರಮಾಣವನ್ನು ದಾಖಲಿಸಬಹುದು.",
    "Only the centre administrator can complete procurement.":
        "ಕೇಂದ್ರದ ಆಡಳಿತಾಧಿಕಾರಿ ಮಾತ್ರ ಖರೀದಿಯನ್ನು ಪೂರ್ಣಗೊಳಿಸಬಹುದು.",
    "Record the measured quantity before completing.":
        "ಪೂರ್ಣಗೊಳಿಸುವ ಮೊದಲು ತೂಕ ಮಾಡಿದ ಪ್ರಮಾಣವನ್ನು ದಾಖಲಿಸಿ.",
    # ---- notifications (stored as codes, rendered in the reader's language)
    "Slot booked. Your token is {token}.": "ಸ್ಲಾಟ್ ಬುಕ್ ಆಯಿತು. ನಿಮ್ಮ ಟೋಕನ್ {token}.",
    "Booking {token}: {label}": "ಬುಕಿಂಗ್ {token}: {label}",
    "Booking {token}: payment {status}": "ಬುಕಿಂಗ್ {token}: ಪಾವತಿ {status}",
    # ---- error pages
    "Page not found": "ಪುಟ ಸಿಗಲಿಲ್ಲ",
    "The page you asked for does not exist.": "ನೀವು ಕೇಳಿದ ಪುಟ ಅಸ್ತಿತ್ವದಲ್ಲಿಲ್ಲ.",
    "Not allowed": "ಅನುಮತಿ ಇಲ್ಲ",
    "You are not allowed to open this page.": "ಈ ಪುಟವನ್ನು ತೆರೆಯಲು ನಿಮಗೆ ಅನುಮತಿ ಇಲ್ಲ.",
    "Something went wrong": "ಏನೋ ತಪ್ಪಾಗಿದೆ",
    "Something went wrong. Please try again.": "ಏನೋ ತಪ್ಪಾಗಿದೆ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    "Go to home page": "ಮುಖಪುಟಕ್ಕೆ ಹೋಗಿ",
    "Language": "ಭಾಷೆ",
}
KN = {k: v.replace("<z>", "\u200c") for k, v in _KN.items()}

# Data that lives in the database (seeded centre / admin names). Only these exact values are translated.
KN_DATA = {
    "Demo APMC Yard": "ಡೆಮೊ ಎಪಿಎಂಸಿ ಯಾರ್ಡ್",
    "APMC Yard": "ಎಪಿಎಂಸಿ ಯಾರ್ಡ್",
    "Bengaluru, Karnataka": "ಬೆಂಗಳೂರು, ಕರ್ನಾಟಕ",
    "Bengaluru, Karnataka (demo data)": "ಬೆಂಗಳೂರು, ಕರ್ನಾಟಕ (ಡೆಮೊ ಡೇಟಾ)",
    "Demo Admin": "ಡೆಮೊ ಆಡಳಿತಾಧಿಕಾರಿ",
    "Centre Admin": "ಕೇಂದ್ರದ ಆಡಳಿತಾಧಿಕಾರಿ",
    "Manjunath Gowda": "ಮಂಜುನಾಥ ಗೌಡ",
    "Basavaraj Patil": "ಬಸವರಾಜ ಪಾಟೀಲ",
    "Lakshmi Naik": "ಲಕ್ಷ್ಮಿ ನಾಯಕ",
}


def current_lang():
    """Cookie choice wins; otherwise follow the browser's language; otherwise English."""
    code = request.cookies.get("lang")
    if code in LANGS:
        return code
    return request.accept_languages.best_match(list(LANGS)) or DEFAULT


def tr(text, **kw):
    s = KN.get(text, text) if current_lang() == "kn" else text
    return s.format(**kw) if kw else s


def tr_data(text):
    """Translate a value stored in the database (centre name etc.); anything else is shown as stored."""
    return KN_DATA.get(text, text) if current_lang() == "kn" else text


def tr_err(exc):
    """Translate a ServiceError, including any status/label parameters it carries."""
    params = {k: (tr(v) if isinstance(v, str) else v) for k, v in getattr(exc, "params", {}).items()}
    return tr(getattr(exc, "msg", str(exc)), **params)


# ---- notifications -------------------------------------------------------------------------------
# New rows are stored as codes ("n:booked|TOKEN", "n:status|TOKEN|STATUS", "n:payment|TOKEN|Completed");
# rows written by older versions hold English sentences, which are recognised and translated too.
def note_code(kind, *args):
    return "n:" + "|".join((kind, *args))


def note_text(message):
    from app.services import status as st
    if message.startswith("n:"):
        kind, *a = message[2:].split("|")
        if kind == "booked":
            return tr("Slot booked. Your token is {token}.", token=a[0])
        if kind == "status":
            return tr("Booking {token}: {label}", token=a[0], label=tr(st.LABELS.get(a[1], a[1])))
        if kind == "payment":
            return tr("Booking {token}: payment {status}", token=a[0], status=tr(a[1]))
    m = re.fullmatch(r"Slot booked\. Your token is (\S+)\.", message)
    if m:
        return tr("Slot booked. Your token is {token}.", token=m[1])
    m = re.fullmatch(r"Booking (\S+): payment (\w+)", message)
    if m:
        return tr("Booking {token}: payment {status}", token=m[1], status=tr(m[2]))
    m = re.fullmatch(r"Booking (\S+): (.+)", message)
    if m:
        return tr("Booking {token}: {label}", token=m[1], label=tr(m[2]))
    return message


def init_app(app):
    from flask import redirect

    app.jinja_env.globals.update(_=tr, tr_data=tr_data, note_text=note_text)

    @app.context_processor
    def _lang_ctx():
        return {"lang": current_lang(), "LANGS": LANGS}

    @app.route("/lang/<code>")
    def set_lang(code):
        nxt = request.args.get("next", "/")
        if not nxt.startswith("/") or nxt.startswith("//") or "\\" in nxt:
            nxt = "/"
        resp = redirect(nxt)
        if code in LANGS:
            resp.set_cookie("lang", code, max_age=365 * 24 * 3600, samesite="Lax", httponly=True,
                            secure=bool(app.config.get("SESSION_COOKIE_SECURE")))
        return resp

    def _page(code, title, text):
        from flask import render_template
        return render_template("error.html", title=title, text=text), code

    @app.errorhandler(404)
    def _404(_e):
        return _page(404, "Page not found", "The page you asked for does not exist.")

    @app.errorhandler(403)
    def _403(_e):
        return _page(403, "Not allowed", "You are not allowed to open this page.")

    @app.errorhandler(500)
    def _500(_e):
        return _page(500, "Something went wrong", "Something went wrong. Please try again.")

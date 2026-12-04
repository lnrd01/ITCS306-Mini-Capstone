# Tool Haven (Django + Tailwind CSS)

Folders: `dj` (settings/urls), `core` (models), `api` (JSON endpoints), `pages` (views + templates), `static`, `utils`.

## Run it (Windows)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py makemigrations core
python manage.py migrate
python manage.py seed_products
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/  and the admin at http://127.0.0.1:8000/admin/

## Admin panel (staff only)

Log in with the superuser you made. Staff go straight to the dashboard at `/manage/`.
To make another admin: open `/admin/`, edit the user, tick "Staff status".

- Dashboard: new orders, pending orders, sales, unread messages, stock watch (low stock and out of stock)
- Orders: list with filters, order detail, change status (cancel puts items back in stock)
- Products: add, edit, delete, upload pictures, quick stock edit, hide from shop
- Payments: on an order, view the receipt, then Confirm or Reject (with a reason). Confirming moves the order to Processing
- Refunds: if a buyer cancels after paying, the order shows "Refund due". Send the money, then press Mark refunded
- Return / refund requests: review the buyer's reason and photo, then Approve, Reject, or Mark refunded (can put items back in stock)
- Messages: read what the Contact form received
- Page content: edit text and images for Home, About, Contact, payment details (GCash number, QR, bank account), and the shop name and logo
- New order alert: red badge on Orders and a pop-up within 20 seconds while you are on any admin page
- Low stock limit is 5. Change `LOW_STOCK_THRESHOLD` in `.env`

## What works

- Separate pages: Home (/), About (/about/), Products (/products/), Contact (/contact/), plus Cart, Log in, Sign up
- Navbar highlights the current page, mobile menu, cart badge
- Contact form -> POST /api/contact/ -> saved as Contact Messages in admin
- Products page with search, Add to cart (session cart, stock checked)
- Cart page: + / - / remove, total, then Checkout (saves an order and lowers stock)
- Sign up, Log in, Log out (Django auth), and "Forgot password?" (emails a reset link that works for 1 hour; see `.env.example` to send real emails)
- Buyers can cancel an order until it is completed, and ask for a return or refund within 7 days after completion (change `RETURN_WINDOW_DAYS` in `.env`)
- Account area (person icon in the navbar): account information with a saved phone and address that fill in at checkout, My orders, Notifications, and Change password
- Notification bell for logged-in users: buyers get order and payment updates (payment confirmed or rejected, order processing, completed, cancelled). Admins see new orders, payments to verify, low stock and unread messages
- Address / phone / email come from `.env`

## API

| Method | URL | Body |
|---|---|---|
| POST | /api/contact/ | name, email, phone?, message |
| GET | /api/products/?q= | |
| POST | /api/cart/add/ | product_id, quantity? |
| POST | /api/cart/update/ | product_id, quantity (0 removes) |
| POST | /api/cart/remove/ | product_id |

## Notes

- Tailwind loads from the CDN so no Node needed. For production, build Tailwind with its CLI.
- Photos in static/img were cropped from the design. Swap them for real photos.
- Checkout: Cash on Delivery places the order right away. GCash and Bank Transfer open a payment page: the buyer sends the money, enters the reference number and uploads a receipt, then the admin confirms it. Orders cannot be processed until payment is confirmed.
- Payment proof pictures are saved in `media/payments/`. For a real shop, store them privately.
- Uploaded pictures are saved in the `media/` folder.

## Sending real emails (Forgot password)

By default the system is in **test mode**: emails are only printed in the terminal. To send real emails with Gmail:

1. In your Google account, turn on **2-Step Verification**.
2. Go to Google account, Security, **App passwords**, and make one. You get 16 letters.
3. Open your `.env` file (in the same folder as `manage.py`) and fill in:
   ```
   EMAIL_HOST_USER=yourname@gmail.com
   EMAIL_HOST_PASSWORD=the16letterapppassword
   ```
4. Stop the server (Ctrl+C) and run `python manage.py runserver` again.
5. Test it: `python manage.py test_email yourname@gmail.com`

Never put the `.env` file on GitHub. It is already in `.gitignore`.
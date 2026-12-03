# Tool Haven

A hardware shopping website with inventory management, made for the ITCS306 Mini Capstone.
Customers can browse tools, add them to a cart, check out, and track their orders.
Admins can manage products, stock, orders, messages, and the website content.

## Group Members

- Christian Lenard Melecia
- Karl Ibrahym Oabel
- Mark Angelo Talento

## Languages and Tools Used

- **Python 3.12** with the **Django 5** framework (backend)
- **HTML** and **Tailwind CSS** (design)
- **JavaScript** (cart, notifications, forms)
- **SQLite** (database)

## How to Run the System

Before you start, install **Python 3.10 or newer** and **Git**. You also need an internet connection, because the design (Tailwind CSS and fonts) loads online.

These steps are for **Windows**. Type each command in the terminal and press Enter.

**1. Download the project**

```
git clone https://github.com/lnrd01/ITCS306-Mini-Capstone.git
cd ITCS306-Mini-Capstone\toolhaven
```

**2. Create and turn on a virtual environment**

```
python -m venv venv
venv\Scripts\activate
```

**3. Install the requirements**

```
pip install -r requirements.txt
```

**4. Make the settings file**

```
copy .env.example .env
```

You can open `.env` to change the shop address, phone number, and email.

**5. Set up the database**

```
python manage.py migrate
```

**6. Add sample products (optional)**

```
python manage.py seed_products
```

**7. Create the admin account**

```
python manage.py createsuperuser
```

Type a username, an email, and a password. Remember them, you will use them to log in as the admin.

**8. Start the system**

```
python manage.py runserver
```

**9. Open it in the browser**

| Page | Link |
|---|---|
| Shop (customers) | http://127.0.0.1:8000/ |
| Log in | http://127.0.0.1:8000/login/ |
| Admin dashboard | http://127.0.0.1:8000/manage/ (log in with the admin account first) |
| Django admin | http://127.0.0.1:8000/admin/ |

To stop the system, press `Ctrl + C` in the terminal.

## Running It Again Next Time

```
cd ITCS306-Mini-Capstone\toolhaven
venv\Scripts\activate
python manage.py runserver
```

## If Something Goes Wrong

- **"No module named django"**: turn on the virtual environment (step 2) and run step 3 again.
- **"no such table" or "no such column"**: run `python manage.py makemigrations core`, then `python manage.py migrate`.
- **The page has no design**: check your internet connection and refresh with `Ctrl + F5`.

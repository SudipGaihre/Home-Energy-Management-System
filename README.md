# Smart Home Energy Management System (SHEMS)

A simple Django web application demonstrating object-oriented design, design patterns, and a working MVC structure for a smart home energy management system.

## Features
- Homeowners, appliances, energy usage tracking, and pricing plans
- Singleton Energy Management System controller
- Factory pattern for appliance creation
- Observer pattern for usage and malfunction notifications
- Strategy pattern for pricing plan cost calculations
- Simple web dashboard and management pages

## Setup
1. Create a Python virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Apply migrations:
   ```bash
   python manage.py migrate
   ```
4. Run the development server:
   ```bash
   python manage.py runserver
   ```
5. Visit `http://127.0.0.1:8000/` in your browser.

## Notes
- The application uses SQLite as the default database.
- Sample data is created automatically when visiting the dashboard if no records exist.
- Use the Django admin site at `/admin/` after creating a superuser with `python manage.py createsuperuser`.

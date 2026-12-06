# MealShare

MealShare is a PostgreSQL and Flask web application for creating, sharing, 
saving, rating, and organizing different recipes into personal meal plans.

## Requirements

- Python 3.13
- PostgreSQL
- Flask 3.1.3
- pg8000 1.31.8

## Database setup

1. Create a PostgreSQL database called 'mealshare'.
2. Open schema.sql using pgAdmin or some other PostgreSQL admin
3. Execute schema.sql while connected to the mealshare database

## Python setup

Install the required packages:

  py -3.13 -m pip install Flask==3.1.3 pg8000==1.31.8

## Database config

The app uses environment variables for database config.

In Window's PowerShell:

  $env:DB_PASSWORD="[your PostgreSQL password]"

This will allow the app to access the database in PostgreSQL.

## Running the app
In the same terminal as you set your PostgreSQL password in, run:

  py -3.13 app.py

And then open:

  http://127.0.0.1:5000

Create a new user to begin using MealShare.

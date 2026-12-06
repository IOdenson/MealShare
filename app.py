from flask import (Flask, render_template, request, redirect, url_for, session)
from werkzeug.security import generate_password_hash, check_password_hash
import pg8000.dbapi
import os


app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "development-secret-key")

# ---------------------------------------------------
# database config
# ---------------------------------------------------

DB_CONFIG = {
    "database": os.getenv("DB_NAME", "mealshare"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD"),
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432"))
}

INGREDIENT_CATEGORIES = [
    "fruit",
    "vegetable",
    "meat",
    "seafood",
    "dairy",
    "grain",
    "legume",
    "herb/spice",
    "condiment",
    "baking",
    "other"
]


def get_db_connection():
    return pg8000.dbapi.connect(**DB_CONFIG)


# ---------------------------------------------------
# home page
# ---------------------------------------------------

@app.route("/")
def home():
    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template(
        "home.html",
        username=session["username"],
        name=session["name"]
    )

# ---------------------------------------------------
# register page
# ---------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    error = None

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not username or not email or not password or not confirm_password:
            error = "All fields are required."

        elif len(username) < 8:
            error = "Username must be at least 8 characters long."

        elif len(username) > 24:
            error = "Username must not be longer than 24 characters."

        elif len(password) < 8:
            error = "Password must be at least 8 characters long."

        elif len(password) > 32:
            error = "Password must not be longer than 32 characters."

        elif not any(character.isdigit() for character in password):
            error = "Password must contain at least one number."

        elif password != confirm_password:
            error = "Passwords do not match."

        else:
            connection = None

            try:
                connection = get_db_connection()
                cursor = connection.cursor()

                cursor.execute(
                    """
                    SELECT U_USERID
                    FROM USERS
                    WHERE U_USERNAME = %s;
                    """,
                    (username,)
                )

                existing_username = cursor.fetchone()

                if existing_username is not None:
                    error = "That username is already in use."

                else:
                    cursor.execute(
                        """
                        SELECT U_USERID
                        FROM USERS
                        WHERE U_EMAIL = %s;
                        """,
                        (email,)
                    )

                    existing_email = cursor.fetchone()

                    if existing_email is not None:
                        error = "That email is already in use."

                    else:
                        password_hash = generate_password_hash(password)

                        cursor.execute(
                            """
                            INSERT INTO USERS (
                                U_USERNAME,
                                U_EMAIL,
                                U_PASSWORDHASH,
                                U_NAME
                            )
                            VALUES (%s, %s, %s, %s)
                            RETURNING U_USERID;
                            """,
                            (
                                username,
                                email,
                                password_hash,
                                name
                            )
                        )

                        user_id = cursor.fetchone()[0]
                        connection.commit()

                        session["user_id"] = user_id
                        session["username"] = username
                        session["name"] = name

                        cursor.close()
                        return redirect(url_for("home"))
                    
                cursor.close()

            except Exception as exception:
                if connection is not None:
                    connection.rollback()

                error = str(exception)

            finally:
                if connection is not None:
                    connection.close()

    return render_template("register.html", error=error)

# ---------------------------------------------------
# login
# ---------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            error = "Username and password are required."

        else:
            connection = None

            try:
                connection = get_db_connection()
                cursor = connection.cursor()

                cursor.execute(
                    """
                    SELECT
                        U_USERID,
                        U_USERNAME,
                        U_PASSWORDHASH,
                        U_NAME
                    FROM USERS
                    WHERE U_USERNAME = %s;
                    """,
                    (username,)
                )

                user = cursor.fetchone()
                cursor.close()

                if user is None:
                    error = "Invalid username or password."

                elif not check_password_hash(user[2], password):
                    error = "Invalid username or password."

                else:
                    session["user_id"] = user[0]
                    session["username"] = user[1]
                    session["name"] = user[3]

                    return redirect(url_for("home"))

            except Exception as exception:
                error = str(exception)

            finally: 

                if connection is not None:
                    connection.close()

    return render_template("login.html", error=error)

# ---------------------------------------------------
# logout
# ---------------------------------------------------

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ---------------------------------------------------
# browse/search recipes
# ---------------------------------------------------

@app.route("/recipes")
def recipes():
    if "user_id" not in session:
        return redirect(url_for("login"))

    search = request.args.get("search", "").strip()

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        if search:
            search_pattern = f"%{search}%"

            cursor.execute(
                """
                SELECT
                    r.R_RECIPEID,
                    r.R_TITLE,
                    r.R_DESCRIPTION,
                    r.R_COOKTIME,
                    r.R_SERVINGS,
                    r.R_CUISINE,
                    r.R_DIETARYTAGS,
                    r.R_CALORIES,
                    r.R_DATECREATED,
                    u.U_USERNAME
                FROM RECIPE r
                JOIN USERS u
                    ON r.R_USERID = u.U_USERID
                WHERE r.R_TITLE ILIKE %s
                    OR r.R_DESCRIPTION ILIKE %s
                    OR r.R_CUISINE ILIKE %s
                ORDER BY r.R_DATECREATED DESC;
                """,
                (search_pattern, search_pattern, search_pattern)
            )

        else:
            cursor.execute(
                """
                SELECT
                    r.R_RECIPEID,
                    r.R_TITLE,
                    r.R_DESCRIPTION,
                    r.R_COOKTIME,
                    r.R_SERVINGS,
                    r.R_CUISINE,
                    r.R_DIETARYTAGS,
                    r.R_CALORIES,
                    r.R_DATECREATED,
                    u.U_USERNAME
                FROM RECIPE r
                JOIN USERS u
                    ON r.R_USERID = u.U_USERID
                ORDER BY r.R_DATECREATED DESC;
                """
            )

        recipe_list = cursor.fetchall()
        cursor.close()

    except Exception as exception:
        recipe_list = []
        error = str(exception)

        return render_template(
            "recipes.html",
            recipes=recipe_list,
            search=search,
            error=error
        )

    finally:
        if connection is not None:
            connection.close()

    return render_template(
        "recipes.html",
        recipes=recipe_list,
        search=search,
        error=None
    )

# ---------------------------------------------------
# recipe details
# ---------------------------------------------------

@app.route("/recipes/<int:recipe_id>")
def recipe_detail(recipe_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                r.R_RECIPEID,
                r.R_USERID,
                r.R_TITLE,
                r.R_DESCRIPTION,
                r.R_INSTRUCTIONS,
                r.R_COOKTIME,
                r.R_SERVINGS,
                r.R_CUISINE,
                r.R_DIETARYTAGS,
                r.R_CALORIES,
                r.R_PROTEIN,
                r.R_FATS,
                r.R_CARBS,
                r.R_DATECREATED,
                u.U_USERNAME
            FROM RECIPE r
            JOIN USERS u
                ON r.R_USERID = u.U_USERID
            WHERE r.R_RECIPEID = %s;
            """,
            (recipe_id,)
        )

        recipe = cursor.fetchone()

        if recipe is None:
            cursor.close()

            return render_template(
                "recipe_detail.html",
                recipe=None,
                ingredients=[],
                ratings=[],
                average_rating=None,
                is_owner=False,
                is_saved=False,
                user_rating=None,
                error="Recipe not found."
            )

        is_owner = recipe[1] == session["user_id"]

        cursor.execute(
            """
            SELECT
                i.I_NAME,
                i.I_CATEGORY,
                ri.RI_QUANTITY,
                ri.RI_UNIT
            FROM RECIPEINGREDIENT ri
            JOIN INGREDIENT i
                ON ri.RI_INGREDIENTID = i.I_INGREDIENTID
            WHERE ri.RI_RECIPEID = %s
            ORDER BY i.I_NAME;
            """,
            (recipe_id,)
        )

        ingredients = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                rg.RG_SCORE,
                rg.RG_COMMENT,
                rg.RG_DATERATED,
                u.U_USERNAME
            FROM RATING rg
            JOIN USERS u
                ON rg.RG_USERID = u.U_USERID
            WHERE rg.RG_RECIPEID = %s
            ORDER BY rg.RG_DATERATED DESC;
            """,
            (recipe_id,)
        )

        ratings = cursor.fetchall()

        cursor.execute(
            """
            SELECT AVG(RG_SCORE)
            FROM RATING
            WHERE RG_RECIPEID = %s;
            """,
            (recipe_id,)
        )

        average_rating = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT 1
            FROM SAVEDRECIPE
            WHERE SR_USERID = %s
                AND SR_RECIPEID = %s;
            """,
            (
                session["user_id"],
                recipe_id
            )
        )

        is_saved = cursor.fetchone() is not None

        cursor.execute(
            """
            SELECT
                RG_SCORE,
                RG_COMMENT
            FROM RATING
            WHERE RG_USERID = %s
                AND RG_RECIPEID = %s;
            """,
            (
                session["user_id"],
                recipe_id
            )
        )

        user_rating = cursor.fetchone()

        cursor.close()

    except Exception as exception:

        return render_template(
            "recipe_detail.html",
            recipe=None,
            ingredients=[],
            ratings=[],
            average_rating=None,
            is_owner=False,
            is_saved=False,
            user_rating=None,
            error=str(exception)
        )

    finally:
        if connection is not None:
            connection.close()

    return render_template(
        "recipe_detail.html",
        recipe=recipe,
        ingredients=ingredients,
        ratings=ratings,
        average_rating=average_rating,
        is_owner=is_owner,
        is_saved=is_saved,
        user_rating=user_rating,
        error=None
    )

# ---------------------------------------------------
# create recipe
# ---------------------------------------------------

@app.route("/recipes/create", methods=["GET", "POST"])
def create_recipe():
    if "user_id" not in session:
        return redirect(url_for("login"))

    error = None

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        instructions = request.form.get("instructions", "").strip()
        cuisine = request.form.get("cuisine", "").strip()
        dietary_tags = request.form.get("dietary_tags", "").strip()

        cook_time_text = request.form.get("cook_time", "").strip()
        servings_text = request.form.get("servings", "").strip()
        calories_text = request.form.get("calories", "").strip()
        protein_text = request.form.get("protein", "").strip()
        fats_text = request.form.get("fats", "").strip()
        carbs_text = request.form.get("carbs", "").strip()

        if not title or not description or not instructions or not cuisine:
            error = "Title, description, instructions, and cuisine are required."

        elif not servings_text:
            error = "Servings are required."

        else:
            try:
                servings = int(servings_text)
                if servings < 1:
                    raise ValueError

            except ValueError:
                error = "Servings must be a whole number of at least 1."


        if error is None:
            try:
                cook_time = int(cook_time_text) if cook_time_text else None
                calories = int(calories_text) if calories_text else None
                protein = float(protein_text) if protein_text else None
                fats = float(fats_text) if fats_text else None
                carbs = float(carbs_text) if carbs_text else None

                if cook_time is not None and cook_time < 0:
                    raise ValueError

                if calories is not None and calories < 0:
                    raise ValueError

                if protein is not None and protein < 0:
                    raise ValueError

                if fats is not None and fats < 0:
                    raise ValueError

                if carbs is not None and carbs < 0:
                    raise ValueError

            except ValueError:
                error = "Cook time, calories, protein, fats, and carbs must contain valid non-negative numbers."

        ingredients = []

        if error is None:
            for number in range(1, 6):
                ingredient_name = request.form.get(f"ingredient_name_{number}", "").strip()
                category = request.form.get(f"ingredient_category_{number}", "").strip()
                quantity_text = request.form.get(f"ingredient_quantity_{number}", "").strip()
                unit = request.form.get(f"ingredient_unit_{number}", "").strip()

                if (
                    not ingredient_name
                    and not category
                    and not quantity_text
                    and not unit
                ):
                    continue

                if (
                    not ingredient_name
                    or not category
                    or not quantity_text
                    or not unit
                ):
                    error = (
                        f"Ingredient {number} is incomplete. "
                        "Enter a name, category, quantity, and unit."
                    )
                    break

                if category not in INGREDIENT_CATEGORIES:
                    error = f"Ingredient {number} has an invalid category."
                    break

                try:
                    quantity = float(quantity_text)

                    if quantity <= 0:
                        raise ValueError

                except ValueError:
                    error = (
                        f"Ingredient {number} quantity must be "
                        "a number greater than 0."
                    )
                    break

                ingredients.append(
                    {
                        "name": ingredient_name,
                        "category": category,
                        "quantity": quantity,
                        "unit": unit
                    }
                )

        if error is None and not ingredients:
            error = "A recipe must contain at least one ingredient."

        if error is None:
            ingredient_names = [
                ingredient["name"].lower()
                for ingredient in ingredients
            ]

            if len(ingredient_names) != len(set(ingredient_names)):
                error = "The same ingredient cannot be added more than once."

        if error is None:
            connection = None

            try:
                connection = get_db_connection()
                cursor = connection.cursor()

                cursor.execute(
                    """
                    INSERT INTO RECIPE (
                        R_USERID,
                        R_TITLE,
                        R_DESCRIPTION,
                        R_INSTRUCTIONS,
                        R_COOKTIME,
                        R_SERVINGS,
                        R_CUISINE,
                        R_DIETARYTAGS,
                        R_CALORIES,
                        R_PROTEIN,
                        R_FATS,
                        R_CARBS
                    )
                    VALUES (
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s
                    )
                    RETURNING R_RECIPEID;
                    """,
                    (
                        session["user_id"],
                        title,
                        description,
                        instructions,
                        cook_time,
                        servings,
                        cuisine,
                        dietary_tags if dietary_tags else None,
                        calories,
                        protein,
                        fats,
                        carbs
                    )
                )

                recipe_id = cursor.fetchone()[0]

                for ingredient in ingredients:
                    cursor.execute(
                        """
                        SELECT I_INGREDIENTID
                        FROM INGREDIENT
                        WHERE LOWER(I_NAME) = LOWER(%s);
                        """,
                        (ingredient["name"],)
                    )

                    existing_ingredient = cursor.fetchone()

                    if existing_ingredient is not None:
                        ingredient_id = existing_ingredient[0]

                    else:
                        cursor.execute(
                            """
                            INSERT INTO INGREDIENT (
                                I_NAME,
                                I_CATEGORY
                            )
                            VALUES (%s, %s)
                            RETURNING I_INGREDIENTID;
                            """,
                            (
                                ingredient["name"],
                                ingredient["category"]
                            )
                        )

                        ingredient_id = cursor.fetchone()[0]

                    cursor.execute(
                        """
                        INSERT INTO RECIPEINGREDIENT (
                            RI_RECIPEID,
                            RI_INGREDIENTID,
                            RI_QUANTITY,
                            RI_UNIT
                        )
                        VALUES (%s, %s, %s, %s);
                        """,
                        (
                            recipe_id,
                            ingredient_id,
                            ingredient["quantity"],
                            ingredient["unit"]
                        )
                    )

                connection.commit()
                cursor.close()

                return redirect(
                    url_for(
                        "recipe_detail",
                        recipe_id=recipe_id
                    )
                )

            except Exception as exception:
                if connection is not None:
                    connection.rollback()

                error = str(exception)

            finally:
                if connection is not None:
                    connection.close()

    return render_template(
        "recipe_form.html",
        error=error,
        ingredient_categories=INGREDIENT_CATEGORIES,
        edit_mode=False,
        recipe=None,
        existing_ingredients=[]
    )

# ---------------------------------------------------
# my recipes
# ---------------------------------------------------

@app.route("/my-recipes")
def my_recipes():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                R_RECIPEID,
                R_TITLE,
                R_DESCRIPTION,
                R_COOKTIME,
                R_SERVINGS,
                R_CUISINE,
                R_DIETARYTAGS,
                R_CALORIES,
                R_DATECREATED
            FROM RECIPE
            WHERE R_USERID = %s
            ORDER BY R_DATECREATED DESC;
            """,
            (session["user_id"],)
        )

        recipe_list = cursor.fetchall()
        cursor.close()

    except Exception as exception:
        recipe_list = []
        error = str(exception)

        return render_template(
            "my_recipes.html",
            recipes=recipe_list,
            error=error
        )

    finally:
        if connection is not None:
            connection.close()

    return render_template(
        "my_recipes.html",
        recipes=recipe_list,
        error=None
    )

# ---------------------------------------------------
# edit recipes
# ---------------------------------------------------

@app.route("/recipes/<int:recipe_id>/edit", methods=["GET", "POST"])
def edit_recipe(recipe_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    error = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                R_RECIPEID,
                R_USERID,
                R_TITLE,
                R_DESCRIPTION,
                R_INSTRUCTIONS,
                R_COOKTIME,
                R_SERVINGS,
                R_CUISINE,
                R_DIETARYTAGS,
                R_CALORIES,
                R_PROTEIN,
                R_FATS,
                R_CARBS
            FROM RECIPE
            WHERE R_RECIPEID = %s
                AND R_USERID = %s;
            """,
            (
                recipe_id,
                session["user_id"]
            )
        )

        recipe = cursor.fetchone()

        if recipe is None:
            cursor.close()

            return redirect(url_for("recipes"))

        if request.method == "GET":
            cursor.execute(
                """
                SELECT
                    i.I_NAME,
                    i.I_CATEGORY,
                    ri.RI_QUANTITY,
                    ri.RI_UNIT
                FROM RECIPEINGREDIENT ri
                JOIN INGREDIENT i
                    ON ri.RI_INGREDIENTID = i.I_INGREDIENTID
                WHERE ri.RI_RECIPEID = %s
                ORDER BY i.I_NAME;
                """,
                (recipe_id,)
            )

            ingredients = cursor.fetchall()
            cursor.close()

            return render_template(
                "recipe_form.html",
                error=None,
                ingredient_categories=INGREDIENT_CATEGORIES,
                edit_mode=True,
                recipe=recipe,
                existing_ingredients=ingredients
            )

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        instructions = request.form.get("instructions", "").strip()
        cuisine = request.form.get("cuisine", "").strip()
        dietary_tags = request.form.get("dietary_tags", "").strip()

        cook_time_text = request.form.get("cook_time", "").strip()
        servings_text = request.form.get("servings", "").strip()
        calories_text = request.form.get("calories", "").strip()
        protein_text = request.form.get("protein", "").strip()
        fats_text = request.form.get("fats", "").strip()
        carbs_text = request.form.get("carbs", "").strip()

        if not title or not description or not instructions or not cuisine:
            error = "Title, description, instructions, and cuisine are required."

        elif not servings_text:
            error = "Servings are required."

        else:
            try:
                servings = int(servings_text)

                if servings < 1:
                    raise ValueError

            except ValueError:
                error = "Servings must be a whole number of at least 1."

        if error is None:
            try:
                cook_time = (
                    int(cook_time_text)
                    if cook_time_text
                    else None
                )

                calories = (
                    int(calories_text)
                    if calories_text
                    else None
                )

                protein = (
                    float(protein_text)
                    if protein_text
                    else None
                )

                fats = (
                    float(fats_text)
                    if fats_text
                    else None
                )

                carbs = (
                    float(carbs_text)
                    if carbs_text
                    else None
                )

                if cook_time is not None and cook_time < 0:
                    raise ValueError

                if calories is not None and calories < 0:
                    raise ValueError

                if protein is not None and protein < 0:
                    raise ValueError

                if fats is not None and fats < 0:
                    raise ValueError

                if carbs is not None and carbs < 0:
                    raise ValueError

            except ValueError:
                error = "Cook time, calories, protein, fats, and carbs must contain valid non-negative numbers."

        ingredients = []

        if error is None:
            for number in range(1, 6):
                ingredient_name = request.form.get(f"ingredient_name_{number}", "").strip()
                category = request.form.get(f"ingredient_category_{number}", "").strip()
                quantity_text = request.form.get(f"ingredient_quantity_{number}", "").strip()
                unit = request.form.get(f"ingredient_unit_{number}", "").strip()

                if (
                    not ingredient_name
                    and not category
                    and not quantity_text
                    and not unit
                ):
                    continue

                if (
                    not ingredient_name
                    or not category
                    or not quantity_text
                    or not unit
                ):
                    error = f"Ingredient {number} is incomplete. Enter a name, category, quantity, and unit."
                    break

                if category not in INGREDIENT_CATEGORIES:
                    error = f"Ingredient {number} has an invalid category."
                    break

                try:
                    quantity = float(quantity_text)

                    if quantity <= 0:
                        raise ValueError

                except ValueError:
                    error = f"Ingredient {number} quantity must be a number greater than 0."
                    break

                ingredients.append(
                    {
                        "name": ingredient_name,
                        "category": category,
                        "quantity": quantity,
                        "unit": unit
                    }
                )

        if error is None and not ingredients:
            error = "A recipe must contain at least one ingredient."

        if error is None:
            ingredient_names = [
                ingredient["name"].lower()
                for ingredient in ingredients
            ]

            if len(ingredient_names) != len(set(ingredient_names)):
                error = "The same ingredient cannot be added more than once."

        if error is None:
            cursor.execute(
                """
                UPDATE RECIPE
                SET
                    R_TITLE = %s,
                    R_DESCRIPTION = %s,
                    R_INSTRUCTIONS = %s,
                    R_COOKTIME = %s,
                    R_SERVINGS = %s,
                    R_CUISINE = %s,
                    R_DIETARYTAGS = %s,
                    R_CALORIES = %s,
                    R_PROTEIN = %s,
                    R_FATS = %s,
                    R_CARBS = %s
                WHERE R_RECIPEID = %s
                    AND R_USERID = %s;
                """,
                (
                    title,
                    description,
                    instructions,
                    cook_time,
                    servings,
                    cuisine,
                    dietary_tags if dietary_tags else None,
                    calories,
                    protein,
                    fats,
                    carbs,
                    recipe_id,
                    session["user_id"]
                )
            )

            cursor.execute(
                """
                DELETE FROM RECIPEINGREDIENT
                WHERE RI_RECIPEID = %s;
                """,
                (recipe_id,)
            )

            for ingredient in ingredients:
                cursor.execute(
                    """
                    SELECT I_INGREDIENTID
                    FROM INGREDIENT
                    WHERE LOWER(I_NAME) = LOWER(%s);
                    """,
                    (ingredient["name"],)
                )

                existing_ingredient = cursor.fetchone()

                if existing_ingredient is not None:
                    ingredient_id = existing_ingredient[0]

                else:
                    cursor.execute(
                        """
                        INSERT INTO INGREDIENT (
                            I_NAME,
                            I_CATEGORY
                        )
                        VALUES (%s, %s)
                        RETURNING I_INGREDIENTID;
                        """,
                        (
                            ingredient["name"],
                            ingredient["category"]
                        )
                    )

                    ingredient_id = cursor.fetchone()[0]

                cursor.execute(
                    """
                    INSERT INTO RECIPEINGREDIENT (
                        RI_RECIPEID,
                        RI_INGREDIENTID,
                        RI_QUANTITY,
                        RI_UNIT
                    )
                    VALUES (%s, %s, %s, %s);
                    """,
                    (
                        recipe_id,
                        ingredient_id,
                        ingredient["quantity"],
                        ingredient["unit"]
                    )
                )

            connection.commit()
            cursor.close()

            return redirect(url_for("recipe_detail", recipe_id=recipe_id))

        cursor.close()

    except Exception as exception:
        if connection is not None:
            connection.rollback()

        error = str(exception)

    finally:
        if connection is not None:
            connection.close()

    return render_template(
        "recipe_form.html",
        error=error,
        ingredient_categories=INGREDIENT_CATEGORIES,
        edit_mode=True,
        recipe=None,
        existing_ingredients=[]
    )

# ---------------------------------------------------
# delete recipe
# ---------------------------------------------------

@app.route("/recipes/<int:recipe_id>/delete", methods=["POST"])
def delete_recipe(recipe_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM RECIPE
            WHERE R_RECIPEID = %s
                AND R_USERID = %s
            """,
            (
                recipe_id,
                session["user_id"]
            )
        )

        connection.commit()
        cursor.close()

    except Exception as exception:
        if connection is not None:
            connection.rollback()

        return f"Unable to delete recipe: {exception}"

    finally:
        if connection is not None:
            connection.close()

    return redirect(url_for("my_recipes"))

# ---------------------------------------------------
# save recipe
# ---------------------------------------------------
@app.route("/recipes/<int:recipe_id>/save", methods=["POST"])
def save_recipe(recipe_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT R_USERID
            FROM RECIPE
            WHERE R_RECIPEID = %s;
            """,
            (recipe_id,)
        )

        recipe = cursor.fetchone()

        if recipe is None:
            cursor.close()
            return redirect(url_for("recipes"))

        if recipe[0] != session["user_id"]:
            cursor.execute(
                """
                INSERT INTO SAVEDRECIPE (
                    SR_USERID,
                    SR_RECIPEID
                )
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING;
                """,
                (
                    session["user_id"],
                    recipe_id
                )
            )

            connection.commit()

        cursor.close()

    except Exception as exception:
        if connection is not None:
            connection.rollback()

        return f"Unable to save recipe: {exception}"

    finally:
        if connection is not None:
            connection.close()

    return redirect(
        url_for("recipe_detail", recipe_id=recipe_id)
    )

# ---------------------------------------------------
# unsave recipe
# ---------------------------------------------------

@app.route("/recipes/<int:recipe_id>/unsave", methods=["POST"])
def unsave_recipe(recipe_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM SAVEDRECIPE
            WHERE SR_USERID = %s
                AND SR_RECIPEID = %s;
            """,
            (
                session["user_id"],
                recipe_id
            )
        )

        connection.commit()
        cursor.close()

    except Exception as exception:
        if connection is not None:
            connection.rollback()

        return f"Unable to remove saved recipe: {exception}"

    finally:
        if connection is not None:
            connection.close()

    return redirect(
        url_for("recipe_detail", recipe_id=recipe_id)
    )

# ---------------------------------------------------
# saved recipes
# ---------------------------------------------------

@app.route("/saved-recipes")
def saved_recipes():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                r.R_RECIPEID,
                r.R_TITLE,
                r.R_DESCRIPTION,
                r.R_COOKTIME,
                r.R_SERVINGS,
                r.R_CUISINE,
                r.R_DIETARYTAGS,
                r.R_CALORIES,
                u.U_USERNAME
            FROM SAVEDRECIPE sr
            JOIN RECIPE r
                ON sr.SR_RECIPEID = r.R_RECIPEID
            JOIN USERS u
                ON r.R_USERID = u.U_USERID
            WHERE sr.SR_USERID = %s
            ORDER BY r.R_DATECREATED DESC;
            """,
            (session["user_id"],)
        )

        recipe_list = cursor.fetchall()
        cursor.close()

    except Exception as exception:
        recipe_list = []
        error = str(exception)

        return render_template(
            "saved_recipes.html",
            recipes=recipe_list,
            error=error
        )

    finally:
        if connection is not None:
            connection.close()

    return render_template(
        "saved_recipes.html",
        recipes=recipe_list,
        error=None
    )

# ---------------------------------------------------
# rate recipe
# ---------------------------------------------------

@app.route("/recipes/<int:recipe_id>/rate", methods=["POST"])
def rate_recipe(recipe_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    score_text = request.form.get("score", "").strip()
    comment = request.form.get("comment", "").strip()

    try:
        score = int(score_text)
        if score < 1 or score > 10:
            raise ValueError

    except ValueError:
        return redirect(url_for("recipe_detail", recipe_id=recipe_id))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT R_USERID
            FROM RECIPE
            WHERE R_RECIPEID = %s;
            """,
            (recipe_id,)
        )

        recipe = cursor.fetchone()

        if recipe is None:
            cursor.close()
            return redirect(url_for("recipes"))

        if recipe[0] != session["user_id"]:
            cursor.execute(
                """
                INSERT INTO RATING (
                    RG_USERID,
                    RG_RECIPEID,
                    RG_SCORE,
                    RG_COMMENT
                )
                VALUES (%s, %s, %s, %s)

                ON CONFLICT (RG_USERID, RG_RECIPEID)
                DO UPDATE SET
                    RG_SCORE = EXCLUDED.RG_SCORE,
                    RG_COMMENT = EXCLUDED.RG_COMMENT,
                    RG_DATERATED = CURRENT_TIMESTAMP;
                """,
                (
                    session["user_id"],
                    recipe_id,
                    score,
                    comment if comment else None
                )
            )

            connection.commit()

        cursor.close()

    except Exception as exception:
        if connection is not None:
            connection.rollback()

        return f"Unable to rate recipe: {exception}"

    finally:
        if connection is not None:
            connection.close()

    return redirect(url_for("recipe_detail", recipe_id=recipe_id))

# ---------------------------------------------------
# delete rating
# ---------------------------------------------------

@app.route("/recipes/<int:recipe_id>/rating/delete", methods=["POST"])
def delete_rating(recipe_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM RATING
            WHERE RG_USERID = %s
                AND RG_RECIPEID = %s;
            """,
            (
                session["user_id"],
                recipe_id
            )
        )

        connection.commit()
        cursor.close()

    except Exception as exception:
        if connection is not None:
            connection.rollback()

        return f"Unable to delete rating: {exception}"

    finally:
        if connection is not None:
            connection.close()

    return redirect(url_for("recipe_detail", recipe_id=recipe_id))

# ---------------------------------------------------
# meal plans
# ---------------------------------------------------

@app.route("/mealplans")
def mealplans():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                MP_MEALPLANID,
                MP_NAME,
                MP_DESCRIPTION,
                MP_STARTDATE,
                MP_ENDDATE,
                MP_ISPUBLIC
            FROM MEALPLAN
            WHERE MP_USERID = %s
            ORDER BY MP_STARTDATE DESC;
            """,
            (session["user_id"],)
        )

        my_plans = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                mp.MP_MEALPLANID,
                mp.MP_NAME,
                mp.MP_DESCRIPTION,
                mp.MP_STARTDATE,
                mp.MP_ENDDATE,
                u.U_USERNAME
            FROM MEALPLAN mp
            JOIN USERS u
                ON mp.MP_USERID = u.U_USERID
            WHERE mp.MP_ISPUBLIC = TRUE
                AND mp.MP_USERID <> %s
            ORDER BY mp.MP_STARTDATE DESC;
            """,
            (session["user_id"],)
        )

        public_plans = cursor.fetchall()
        cursor.close()

    except Exception as exception:
        my_plans = []
        public_plans = []
        error = str(exception)

        return render_template(
            "mealplans.html",
            my_plans=my_plans,
            public_plans=public_plans,
            error=error
        )

    finally:
        if connection is not None:
            connection.close()

    return render_template(
        "mealplans.html",
        my_plans=my_plans,
        public_plans=public_plans,
        error=None
    )

# ---------------------------------------------------
# create meal plan
# ---------------------------------------------------

@app.route("/mealplans/create", methods=["GET", "POST"])
def create_mealplan():
    if "user_id" not in session:
        return redirect(url_for("login"))

    error = None

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        start_date = request.form.get("start_date", "").strip()
        end_date = request.form.get("end_date", "").strip()
        is_public = request.form.get("is_public") == "on"

        if not name or not start_date or not end_date:
            error = "Name, start date, and end date are required."

        else:
            connection = None

            try:
                connection = get_db_connection()
                cursor = connection.cursor()

                cursor.execute(
                    """
                    INSERT INTO MEALPLAN (
                        MP_USERID,
                        MP_NAME,
                        MP_DESCRIPTION,
                        MP_STARTDATE,
                        MP_ENDDATE,
                        MP_ISPUBLIC
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING MP_MEALPLANID;
                    """,
                    (
                        session["user_id"],
                        name,
                        description if description else None,
                        start_date,
                        end_date,
                        is_public
                    )
                )

                mealplan_id = cursor.fetchone()[0]

                connection.commit()
                cursor.close()

                return redirect(
                    url_for(
                        "mealplan_detail",
                        mealplan_id=mealplan_id
                    )
                )

            except Exception:
                if connection is not None:
                    connection.rollback()

                error = "Unable to create meal plan. Make sure the end date is not before the start date and the plan is no longer than 7 days."

            finally:
                if connection is not None:
                    connection.close()

    return render_template(
        "mealplan_form.html",
        error=error,
        edit_mode=False,
        mealplan=None
    )

# ---------------------------------------------------
# meal plan details
# ---------------------------------------------------

@app.route("/mealplans/<int:mealplan_id>")
def mealplan_detail(mealplan_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                mp.MP_MEALPLANID,
                mp.MP_USERID,
                mp.MP_NAME,
                mp.MP_DESCRIPTION,
                mp.MP_STARTDATE,
                mp.MP_ENDDATE,
                mp.MP_ISPUBLIC,
                u.U_USERNAME
            FROM MEALPLAN mp
            JOIN USERS u
                ON mp.MP_USERID = u.U_USERID
            WHERE mp.MP_MEALPLANID = %s
            """,
            (mealplan_id,)
        )

        mealplan = cursor.fetchone()

        if mealplan is None:
            cursor.close()
            return redirect(url_for("mealplans"))

        is_owner = mealplan[1] == session["user_id"]

        if not mealplan[6] and not is_owner:
            cursor.close()
            return redirect(url_for("mealplans"))

        plan_length = (mealplan[5] - mealplan[4]).days + 1

        cursor.execute(
            """
            SELECT
                pr.PR_DAYNUMBER,
                pr.PR_MEALTYPE,
                pr.PR_PLANNEDSERVINGS,
                r.R_RECIPEID,
                r.R_TITLE
            FROM PLANRECIPE pr
            JOIN RECIPE r
                ON pr.PR_RECIPEID = r.R_RECIPEID
            WHERE pr.PR_MEALPLANID = %s
            ORDER BY
                pr.PR_DAYNUMBER,
                CASE pr.PR_MEALTYPE
                    WHEN 'breakfast' THEN 1
                    WHEN 'lunch' THEN 2
                    WHEN 'dinner' THEN 3
                    WHEN 'snack' THEN 4
                    WHEN 'dessert' THEN 5
                END,
                r.R_TITLE;
            """,
            (mealplan_id,)
        )

        plan_recipes = cursor.fetchall()
        available_recipes = []

        if is_owner:
            cursor.execute(
                """
                SELECT DISTINCT
                    r.R_RECIPEID,
                    r.R_TITLE
                FROM RECIPE r
                LEFT JOIN SAVEDRECIPE sr
                    ON sr.SR_RECIPEID = r.R_RECIPEID
                    AND sr.SR_USERID = %s
                WHERE r.R_USERID = %s
                    OR sr.SR_USERID = %s
                ORDER BY r.R_TITLE;
                """,
                (
                    session["user_id"],
                    session["user_id"],
                    session["user_id"]
                )
            )

            available_recipes = cursor.fetchall()

        cursor.close()

    except Exception as exception:
        return f"Unable to load meal plan: {exception}"

    finally:
        if connection is not None:
            connection.close()

    return render_template(
        "mealplan_detail.html",
        mealplan=mealplan,
        plan_length=plan_length,
        plan_recipes=plan_recipes,
        available_recipes=available_recipes,
        is_owner=is_owner
    )

# ---------------------------------------------------
# add recipe to meal plan
# ---------------------------------------------------

@app.route("/mealplans/<int:mealplan_id>/recipes/add", methods=["POST"])
def add_plan_recipe(mealplan_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    recipe_id_text = request.form.get("recipe_id", "").strip()
    day_number_text = request.form.get("day_number", "").strip()
    meal_type = request.form.get("meal_type", "").strip()
    servings_text = request.form.get("servings", "").strip()

    valid_meal_types = [
        "breakfast",
        "lunch",
        "dinner",
        "snack",
        "dessert"
    ]

    try:
        recipe_id = int(recipe_id_text)
        day_number = int(day_number_text)
        servings = int(servings_text)

        if servings < 1:
            raise ValueError

    except ValueError:
        return redirect(url_for("mealplan_detail", mealplan_id=mealplan_id))

    if meal_type not in valid_meal_types:
        return redirect(url_for("mealplan_detail", mealplan_id=mealplan_id))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                MP_STARTDATE,
                MP_ENDDATE
            FROM MEALPLAN
            WHERE MP_MEALPLANID = %s
                AND MP_USERID = %s;
            """,
            (
                mealplan_id,
                session["user_id"]
            )
        )

        mealplan = cursor.fetchone()
        if mealplan is None:
            cursor.close()
            return redirect(url_for("mealplans"))

        plan_length = (mealplan[1] - mealplan[0]).days + 1

        if day_number < 1 or day_number > plan_length:
            cursor.close()
            return redirect(url_for("mealplan_detail", mealplan_id=mealplan_id))

        cursor.execute(
            """
            SELECT R_RECIPEID
            FROM RECIPE
            WHERE R_RECIPEID = %s;
            """,
            (recipe_id,)
        )

        if cursor.fetchone() is None:
            cursor.close()

            return redirect(
                url_for(
                    "mealplan_detail",
                    mealplan_id=mealplan_id
                )
            )

        cursor.execute(
            """
            INSERT INTO PLANRECIPE (
                PR_MEALPLANID,
                PR_RECIPEID,
                PR_MEALTYPE,
                PR_DAYNUMBER,
                PR_PLANNEDSERVINGS
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING;
            """,
            (
                mealplan_id,
                recipe_id,
                meal_type,
                day_number,
                servings
            )
        )

        connection.commit()
        cursor.close()

    except Exception as exception:
        if connection is not None:
            connection.rollback()

        return f"Unable to add recipe to meal plan: {exception}"

    finally:
        if connection is not None:
            connection.close()

    return redirect(url_for("mealplan_detail", mealplan_id=mealplan_id))

# ---------------------------------------------------
# remove recipe from plan
# ---------------------------------------------------

@app.route("/mealplans/<int:mealplan_id>/recipes/remove", methods=["POST"])
def remove_plan_recipe(mealplan_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    recipe_id = request.form.get("recipe_id")
    day_number = request.form.get("day_number")
    meal_type = request.form.get("meal_type")

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM PLANRECIPE
            WHERE PR_MEALPLANID = %s
                AND PR_RECIPEID = %s
                AND PR_DAYNUMBER = %s
                AND PR_MEALTYPE = %s
                AND PR_MEALPLANID IN (
                    SELECT MP_MEALPLANID
                    FROM MEALPLAN
                    WHERE MP_USERID = %s
                )
            """,
            (
                mealplan_id,
                recipe_id,
                day_number,
                meal_type,
                session["user_id"]
            )
        )

        connection.commit()
        cursor.close()

    except Exception as exception:
        if connection is not None:
            connection.rollback()

        return f"Unable to remove recipe: {exception}"

    finally:
        if connection is not None:
            connection.close()

    return redirect(url_for("mealplan_detail", mealplan_id=mealplan_id))

# ---------------------------------------------------
# edit meal plan
# ---------------------------------------------------

@app.route("/mealplans/<int:mealplan_id>/edit", methods=["GET", "POST"])
def edit_mealplan(mealplan_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    error = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                MP_MEALPLANID,
                MP_USERID,
                MP_NAME,
                MP_DESCRIPTION,
                MP_STARTDATE,
                MP_ENDDATE,
                MP_ISPUBLIC
            FROM MEALPLAN
            WHERE MP_MEALPLANID = %s
                AND MP_USERID = %s;
            """,
            (
                mealplan_id,
                session["user_id"]
            )
        )

        mealplan = cursor.fetchone()

        if mealplan is None:
            cursor.close()
            return redirect(url_for("mealplans"))

        if request.method == "GET":
            cursor.close()

            return render_template(
                "mealplan_form.html",
                error=None,
                edit_mode=True,
                mealplan=mealplan
            )

        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        start_date = request.form.get("start_date", "").strip()
        end_date = request.form.get("end_date", "").strip()
        is_public = request.form.get("is_public") == "on"

        if not name or not start_date or not end_date:
            error = "Name, start date, and end date are required."

        else:
            cursor.execute(
                """
                UPDATE MEALPLAN
                SET
                    MP_NAME = %s,
                    MP_DESCRIPTION = %s,
                    MP_STARTDATE = %s,
                    MP_ENDDATE = %s,
                    MP_ISPUBLIC = %s
                WHERE MP_MEALPLANID = %s
                    AND MP_USERID = %s;
                """,
                (
                    name,
                    description if description else None,
                    start_date,
                    end_date,
                    is_public,
                    mealplan_id,
                    session["user_id"]
                )
            )

            cursor.execute(
                """
                DELETE FROM PLANRECIPE
                WHERE PR_MEALPLANID = %s
                    AND PR_DAYNUMBER >
                        (
                            SELECT (MP_ENDDATE - MP_STARTDATE) + 1
                            FROM MEALPLAN
                            WHERE MP_MEALPLANID = %s
                        );
                """,
                (
                    mealplan_id,
                    mealplan_id
                )
            )

            connection.commit()
            cursor.close()

            return redirect(url_for("mealplan_detail", mealplan_id=mealplan_id))
        
        cursor.close()

    except Exception:
        if connection is not None:
            connection.rollback()

        error = "Unable to update meal plan. Make sure the dates are valid and the plan is no longer than 7 days."

    finally:
        if connection is not None:
            connection.close()

    return render_template(
        "mealplan_form.html",
        error=error,
        edit_mode=True,
        mealplan=mealplan
    )

# ---------------------------------------------------
# delete meal plan
# ---------------------------------------------------

@app.route("/mealplans/<int:mealplan_id>/delete", methods=["POST"])
def delete_mealplan(mealplan_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM MEALPLAN
            WHERE MP_MEALPLANID = %s
                AND MP_USERID = %s;
            """,
            (
                mealplan_id,
                session["user_id"]
            )
        )

        connection.commit()
        cursor.close()

    except Exception as exception:
        if connection is not None:
            connection.rollback()

        return f"Unable to delete meal plan: {exception}"

    finally:
        if connection is not None:
            connection.close()

    return redirect(url_for("mealplans"))

# ---------------------------------------------------
# program entry point
# ---------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)

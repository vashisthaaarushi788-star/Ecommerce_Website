from flask import Flask, render_template, request, redirect, url_for,flash,session
import mysql.connector
from datetime import date
app = Flask(__name__)
app.secret_key = "shopsphere_secret_key"

def connect_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="aakriti10",
        database="ecommerce"
    )
@app.route('/')
def home():

    search = request.args.get('search')
    category = request.args.get('category')
    sort = request.args.get('sort')

    conn = connect_db()
    cursor = conn.cursor()

    query = "SELECT * FROM products WHERE 1=1"
    values = []

    if search:
        query += " AND product_name LIKE %s"
        values.append("%" + search + "%")

    if category:
        query += " AND category=%s"
        values.append(category)
    if sort == "low":
        query += " ORDER BY price ASC"
    elif sort == "high":
        query += " ORDER BY price DESC"
    elif sort == "az":
        query += " ORDER BY product_name ASC"
    elif sort == "za":
        query += " ORDER BY product_name DESC"

    cursor.execute(query, values)
    products = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "index.html",
        products=products
    )
@app.route('/signup', methods=['GET','POST'])
def signup():

    if request.method == 'POST':

        username = request.form['username']
        password = request.form['password']

        conn = connect_db()
        cursor = conn.cursor()

        sql = """
        INSERT INTO users(username,password)
        VALUES(%s,%s)
        """

        cursor.execute(sql,(username,password))

        conn.commit()

        cursor.close()
        conn.close()

        flash("🎉 Registration successful! Please login.")
        return redirect(url_for('login'))

    return render_template("signup.html")
@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        username = request.form['username']
        password = request.form['password']

        conn = connect_db()
        cursor = conn.cursor()

        sql = """
        SELECT * FROM users
        WHERE username=%s AND password=%s
        """

        cursor.execute(sql, (username, password))

        user = cursor.fetchone()

        cursor.close()
        conn.close()

        if user:
            session['user_id'] = user[0]
            session['username'] = user[1]
            flash(f"👋 Welcome {user[1]}!")
            return redirect(url_for('home'))
        else:
            flash("❌ Invalid Username or Password!")
            return redirect(url_for('login'))
    return render_template("login.html")
@app.route('/add_to_cart/<int:product_id>')
def add_to_cart(product_id):

    conn = connect_db()
    cursor = conn.cursor()

    user_id = session['user_id']
    cursor.execute("""
    SELECT customer_id
    FROM customers
    WHERE user_id=%s
    """, (user_id,))
    customer_id = cursor.fetchone()[0]
    # Get product price
    cursor.execute(
        "SELECT price FROM products WHERE product_id=%s",
        (product_id,)
    )
    product = cursor.fetchone()
    price = product[0]
    cursor.execute("""
    SELECT stock
    FROM products
    WHERE product_id=%s
    """, (product_id,))
    stock = cursor.fetchone()[0]
    
    # Check if product already exists in cart
    cursor.execute(
        """
        SELECT quantity
        FROM cart
        WHERE customer_id=%s AND product_id=%s
        """,
        (customer_id, product_id)
    )

    item = cursor.fetchone()
    if stock == 0:
        cursor.close()
        conn.close()
        flash("❌ This product is currently out of stock.")
        return redirect(url_for('product', product_id=product_id))
    if item:

        new_quantity = item[0] + 1
        if new_quantity > stock:
            cursor.close()
            conn.close()
        flash(f"❌ Only {stock} item(s) available in stock.")
        return redirect(url_for('cart'))    
        new_subtotal = new_quantity * price
        cursor.execute(
            """
            UPDATE cart
            SET quantity=%s,
                subtotal=%s
            WHERE customer_id=%s
            AND product_id=%s
            """,
        (new_quantity, new_subtotal, customer_id, product_id)
    )

    else:
        cursor.execute(
            """
            INSERT INTO cart(customer_id, product_id, quantity, subtotal)
            VALUES(%s,%s,%s,%s)
            """,
            (customer_id, product_id, 1, price)
        )

    conn.commit()

    cursor.close()
    conn.close()

    flash("🛒 Product added to cart successfully!")
    return redirect(url_for('product', product_id=product_id))
@app.route('/cart')
def cart():

    if 'user_id' not in session:
        flash("Please login first.")
        return redirect(url_for('login'))

    conn = connect_db()
    cursor = conn.cursor()

    user_id = session['user_id']

    cursor.execute("""
    SELECT customer_id
    FROM customers
    WHERE user_id=%s
    """, (user_id,))

    customer = cursor.fetchone()

    if not customer:
        flash("Customer profile not found.")
        cursor.close()
        conn.close()
        return redirect(url_for('home'))

    customer_id = customer[0]

    cursor.execute("""
    SELECT cart.cart_id,
           products.product_id,
           products.product_name,
           products.price,
           products.image_url,
           cart.quantity,
           cart.subtotal
    FROM cart
    JOIN products
    ON cart.product_id = products.product_id
    WHERE cart.customer_id=%s
    """, (customer_id,))

    items = cursor.fetchall()

    grand_total = 0

    for item in items:
        grand_total += item[6]

    cursor.close()
    conn.close()

    return render_template(
        "cart.html",
        items=items,
        grand_total=grand_total
    )
@app.route('/checkout')
def checkout():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT products.product_name,
           products.price,
           cart.quantity,
           cart.subtotal
    FROM cart
    JOIN products
    ON cart.product_id = products.product_id
    WHERE cart.customer_id=101
    """)

    items = cursor.fetchall()

    total = 0

    for item in items:
        total += item[3]

    cursor.close()
    conn.close()

    return render_template(
        "checkout.html",
        items=items,
        total=total
    )
@app.route('/place_order')
def place_order():

    conn = connect_db()
    cursor = conn.cursor()

    # Calculate total amount
    cursor.execute("""
    SELECT SUM(subtotal)
    FROM cart
    WHERE customer_id=101
    """)

    total = cursor.fetchone()[0]

    # Create order
    cursor.execute("""
    INSERT INTO orders
    (customer_id,order_date,total_amount,order_status)

    VALUES(%s,%s,%s,%s)
    """,(101,date.today(),total,"Placed"))

    conn.commit()

    # Get new order ID
    order_id = cursor.lastrowid

    # Get cart items
    cursor.execute("""
    SELECT product_id,quantity
    FROM cart
    WHERE customer_id=101
    """)

    items = cursor.fetchall()

    for product_id, quantity in items:

        cursor.execute(
            "SELECT price FROM products WHERE product_id=%s",
            (product_id,)
        )

        price = cursor.fetchone()[0]

        cursor.execute("""
        INSERT INTO order_item
        (order_id,product_id,quantity,price)

        VALUES(%s,%s,%s,%s)
        """,(order_id,product_id,quantity,price))
        cursor.execute("""
        UPDATE products
        SET stock = stock - %s
        WHERE product_id = %s
        """, (quantity, product_id))
    # Save payment record
    cursor.execute("""
    INSERT INTO payments
    (order_id, payment_method, payment_status, payment_date)
    VALUES(%s, %s, %s, %s)
    """, (
        order_id,
        "Cash on Delivery",
        "Paid",
        date.today()
    ))
    # Empty the cart
    cursor.execute("""
    DELETE FROM cart
    WHERE customer_id=101
    """)

    conn.commit()

    cursor.close()
    conn.close()

    return render_template("order_success.html")    
@app.route('/remove_from_cart/<int:cart_id>')
def remove_from_cart(cart_id):

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM cart WHERE cart_id=%s",
        (cart_id,)
    )

    conn.commit()

    cursor.close()
    conn.close()

    return redirect(url_for('cart'))
@app.route('/increase_quantity/<int:cart_id>')
def increase_quantity(cart_id):

    conn = connect_db()
    cursor = conn.cursor()

    # Get current quantity and product
    cursor.execute("""
    SELECT quantity, product_id
    FROM cart
    WHERE cart_id=%s
    """, (cart_id,))

    quantity, product_id = cursor.fetchone()

    # Get product price
    cursor.execute("""
    SELECT price
    FROM products
    WHERE product_id=%s
    """, (product_id,))

    price = cursor.fetchone()[0]
    # Get available stock
    cursor.execute("""
    SELECT stock
    FROM products
    WHERE product_id=%s
    """, (product_id,))
    stock = cursor.fetchone()[0]
    if quantity >= stock:
        cursor.close()
        conn.close()
        return f"""
        <h2 style='text-align:center; color:red; margin-top:80px;'>
            ❌ Only {stock} item(s) available in stock.
        </h2>

        <center>
            <a href='/cart'>
                <button style='padding:12px 25px;'>
                    Back to Cart
                </button>
            </a>
        </center>
        """

    quantity += 1
    subtotal = quantity * price
    cursor.execute("""
    UPDATE cart
    SET quantity=%s,
        subtotal=%s
    WHERE cart_id=%s
    """, (quantity, subtotal, cart_id))

    conn.commit()

    cursor.close()
    conn.close()

    return redirect(url_for('cart'))
@app.route('/decrease_quantity/<int:cart_id>')
def decrease_quantity(cart_id):

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT quantity, product_id
    FROM cart
    WHERE cart_id=%s
    """, (cart_id,))

    quantity, product_id = cursor.fetchone()

    if quantity > 1:

        cursor.execute("""
        SELECT price
        FROM products
        WHERE product_id=%s
        """, (product_id,))

        price = cursor.fetchone()[0]

        quantity -= 1
        subtotal = quantity * price

        cursor.execute("""
        UPDATE cart
        SET quantity=%s,
            subtotal=%s
        WHERE cart_id=%s
        """, (quantity, subtotal, cart_id))

    conn.commit()

    cursor.close()
    conn.close()

    return redirect(url_for('cart'))
@app.route('/product/<int:product_id>')
def product(product_id):

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT *
    FROM products
    WHERE product_id=%s
    """, (product_id,))

    product = cursor.fetchone()

    cursor.close()
    conn.close()

    return render_template(
        "product.html",
        product=product
    )
@app.route('/orders')
def orders():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT order_id,
           order_date,
           total_amount,
           order_status
    FROM orders
    WHERE customer_id=101
    ORDER BY order_date DESC
    """)

    orders = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "orders.html",
        orders=orders
    )
@app.route('/logout')
def logout():
    return redirect(url_for('login'))
@app.route('/payments')
def payments():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT payment_id,
           order_id,
           payment_method,
           payment_status,
           payment_date
    FROM payments
    ORDER BY payment_date DESC
    """)

    payment_list = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "payments.html",
        payments=payment_list
    )
@app.route('/admin')
def admin():

    conn = connect_db()
    cursor = conn.cursor()

    # Total Customers
    cursor.execute("SELECT COUNT(*) FROM customers")
    total_customers = cursor.fetchone()[0]

    # Total Products
    cursor.execute("SELECT COUNT(*) FROM products")
    total_products = cursor.fetchone()[0]

    # Total Orders
    cursor.execute("SELECT COUNT(*) FROM orders")
    total_orders = cursor.fetchone()[0]

    # Total Payments
    cursor.execute("SELECT COUNT(*) FROM payments")
    total_payments = cursor.fetchone()[0]

    cursor.close()
    conn.close()

    return render_template(
        "admin.html",
        total_customers=total_customers,
        total_products=total_products,
        total_orders=total_orders,
        total_payments=total_payments
    )
@app.route('/manage_products')
def manage_products():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT product_id,
           product_name,
           category,
           price,
           stock
    FROM products
    """)

    products = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "manage_products.html",
        products=products
    )
@app.route('/add_product', methods=['GET', 'POST'])
def add_product():

    if request.method == 'POST':

        product_name = request.form['product_name']
        category = request.form['category']
        price = request.form['price']
        stock = request.form['stock']

        conn = connect_db()
        cursor = conn.cursor()

        cursor.execute("""
        INSERT INTO products
        (product_name, category, price, stock)

        VALUES(%s,%s,%s,%s)
        """, (product_name, category, price, stock))

        conn.commit()

        cursor.close()
        conn.close()

        return redirect(url_for('manage_products'))

    return render_template("add_product.html")
@app.route('/edit_product/<int:product_id>', methods=['GET', 'POST'])
def edit_product(product_id):

    conn = connect_db()
    cursor = conn.cursor()

    if request.method == 'POST':

        product_name = request.form['product_name']
        category = request.form['category']
        price = request.form['price']
        stock = request.form['stock']

        cursor.execute("""
        UPDATE products
        SET product_name=%s,
            category=%s,
            price=%s,
            stock=%s
        WHERE product_id=%s
        """, (
            product_name,
            category,
            price,
            stock,
            product_id
        ))

        conn.commit()

        cursor.close()
        conn.close()

        return redirect(url_for('manage_products'))

    cursor.execute("""
    SELECT product_name,
           category,
           price,
           stock
    FROM products
    WHERE product_id=%s
    """, (product_id,))

    product = cursor.fetchone()

    cursor.close()
    conn.close()

    return render_template(
        "edit_product.html",
        product=product,
        product_id=product_id
    )
@app.route('/delete_product/<int:product_id>')
def delete_product(product_id):

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    DELETE FROM products
    WHERE product_id=%s
    """, (product_id,))

    conn.commit()

    cursor.close()
    conn.close()

    return redirect(url_for('manage_products'))
@app.route('/customers')
def customers():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT customer_id,
           customer_name,
           phone,
           email,
           address
    FROM customers
    ORDER BY customer_id
    """)

    customers = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "customers.html",
        customers=customers
    )
@app.route('/admin_orders')
def admin_orders():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT orders.order_id,
           customers.customer_name,
           orders.order_date,
           orders.total_amount,
           orders.order_status
    FROM orders
    JOIN customers
    ON orders.customer_id = customers.customer_id
    ORDER BY orders.order_id DESC
    """)

    order_list = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "admin_orders.html",
        orders=order_list
    )
@app.route('/update_order_status/<int:order_id>')
def update_order_status(order_id):

    conn = connect_db()
    cursor = conn.cursor()

    # Get current status
    cursor.execute("""
    SELECT order_status
    FROM orders
    WHERE order_id=%s
    """, (order_id,))

    status = cursor.fetchone()[0]

    # Decide next status
    if status == "Placed":
        new_status = "Processing"

    elif status == "Processing":
        new_status = "Shipped"

    elif status == "Shipped":
        new_status = "Delivered"

    else:
        new_status = "Delivered"

    cursor.execute("""
    UPDATE orders
    SET order_status=%s
    WHERE order_id=%s
    """, (new_status, order_id))

    conn.commit()

    cursor.close()
    conn.close()

    return redirect(url_for('admin_orders'))
@app.route('/admin_payments')
def admin_payments():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT payments.payment_id,
           payments.order_id,
           customers.customer_name,
           payments.payment_method,
           payments.payment_status,
           payments.payment_date
    FROM payments
    JOIN orders
        ON payments.order_id = orders.order_id
    JOIN customers
        ON orders.customer_id = customers.customer_id
    ORDER BY payments.payment_id DESC
    """)

    payment_list = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "admin_payments.html",
        payments=payment_list
    )
@app.route('/add_to_wishlist/<int:product_id>')
def add_to_wishlist(product_id):

    if 'user_id' not in session:
        flash("Please login first.")
        return redirect(url_for('login'))

    conn = connect_db()
    cursor = conn.cursor()

    user_id = session['user_id']

    cursor.execute("""
    SELECT customer_id
    FROM customers
    WHERE user_id=%s
    """, (user_id,))

    customer = cursor.fetchone()

    if not customer:
        flash("Customer profile not found.")
        cursor.close()
        conn.close()
        return redirect(url_for('home'))

    customer_id = customer[0]

    cursor.execute("""
    SELECT *
    FROM wishlist
    WHERE customer_id=%s
    AND product_id=%s
    """, (customer_id, product_id))

    item = cursor.fetchone()

    if not item:

        cursor.execute("""
        INSERT INTO wishlist(customer_id, product_id)
        VALUES(%s, %s)
        """, (customer_id, product_id))

        conn.commit()

        flash("❤️ Product added to wishlist!")

    else:
        flash("❤️ Product is already in your wishlist!")

    cursor.close()
    conn.close()

    return redirect(url_for('home'))
@app.route('/wishlist')
def wishlist():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT wishlist.wishlist_id,
           products.product_name,
           products.price,
           products.image_url
    FROM wishlist
    JOIN products
    ON wishlist.product_id=products.product_id
    WHERE wishlist.customer_id=101
    """)

    items = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "wishlist.html",
        items=items
    )
@app.route('/product/<int:product_id>')
def product_details(product_id):

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM products
        WHERE product_id=%s
    """, (product_id,))
    product = cursor.fetchone()

    cursor.close()
    conn.close()
    print(reviews)

    return render_template(
        "product_details.html",
        product=product,
    )
@app.route('/add_review/<int:product_id>', methods=['POST'])
def add_review(product_id):

    if 'user_id' not in session:
        flash("Please login first.")
        return redirect(url_for('login'))

    conn = connect_db()
    cursor = conn.cursor()

    user_id = session['user_id']

    cursor.execute("""
    SELECT customer_id
    FROM customers
    WHERE user_id=%s
    """, (user_id,))

    customer = cursor.fetchone()

    if not customer:
        flash("Customer profile not found.")
        cursor.close()
        conn.close()
        return redirect(url_for('home'))

    customer_id = customer[0]

    rating = request.form['rating']
    review = request.form['review']

    cursor.execute("""
    INSERT INTO reviews
    (product_id, customer_id, rating, review, review_date)
    VALUES(%s,%s,%s,%s,%s)
    """, (product_id, customer_id, rating, review, date.today()))

    conn.commit()

    cursor.close()
    conn.close()

    flash("⭐ Review added successfully!")

    return redirect(url_for('product', product_id=product_id))
@app.route('/remove_from_wishlist/<int:wishlist_id>')
def remove_from_wishlist(wishlist_id):

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM wishlist
        WHERE wishlist_id=%s
    """, (wishlist_id,))

    conn.commit()

    cursor.close()
    conn.close()

    return redirect(url_for('wishlist'))
@app.route('/move_to_cart/<int:wishlist_id>')
def move_to_cart(wishlist_id):

    conn = connect_db()
    cursor = conn.cursor()

    # Get product_id from wishlist
    cursor.execute("""
        SELECT product_id
        FROM wishlist
        WHERE wishlist_id=%s
    """, (wishlist_id,))

    result = cursor.fetchone()

    if result:

        product_id = result[0]

        # Get product price
        cursor.execute("""
            SELECT price
            FROM products
            WHERE product_id=%s
        """, (product_id,))

        price = cursor.fetchone()[0]

        # Check if product already exists in cart
        cursor.execute("""
            SELECT cart_id, quantity
            FROM cart
            WHERE customer_id=%s
            AND product_id=%s
        """, (101, product_id))

        cart_item = cursor.fetchone()

        if cart_item:
            # Increase quantity
            new_quantity = cart_item[1] + 1
            new_subtotal = new_quantity * price

            cursor.execute("""
                UPDATE cart
                SET quantity=%s,
                    subtotal=%s
                WHERE cart_id=%s
            """, (new_quantity, new_subtotal, cart_item[0]))

        else:
            # Add new product
            cursor.execute("""
                INSERT INTO cart
                (customer_id, product_id, quantity, subtotal)
                VALUES(%s,%s,%s,%s)
            """, (101, product_id, 1, price))

        # Remove from wishlist
        cursor.execute("""
            DELETE FROM wishlist
            WHERE wishlist_id=%s
        """, (wishlist_id,))

        conn.commit()

    cursor.close()
    conn.close()

    return redirect(url_for('cart'))
@app.route('/profile')
def profile():
    if 'user_id' not in session:
        flash("Please login first.")
        return redirect(url_for('login'))

    user_id = session['user_id']
    
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT customers.customer_id,
           users.username,
           customers.customer_name,
           customers.phone,
           customers.email,
           customers.address
    FROM users
    JOIN customers
    ON users.user_id = customers.user_id
    WHERE users.user_id=%s
    """,(user_id,))

    user = cursor.fetchone()

    customer_id = user[0]

    cursor.execute("""
    SELECT COUNT(*)
    FROM wishlist
    WHERE customer_id=%s
    """,(customer_id,))
    wishlist = cursor.fetchone()[0]

    cursor.execute("""
    SELECT COUNT(*)
    FROM cart
    WHERE customer_id=%s
    """,(customer_id,))
    cart = cursor.fetchone()[0]

    cursor.execute("""
    SELECT COUNT(*)
    FROM orders
    WHERE customer_id=%s
    """,(customer_id,))
    orders = cursor.fetchone()[0]

    cursor.close()
    conn.close()

    return render_template(
        "profile.html",
        user=user,
        wishlist=wishlist,
        cart=cart,
        orders=orders
    )
@app.route('/edit_profile', methods=['GET', 'POST'])
def edit_profile():

    if 'user_id' not in session:
        flash("Please login first.")
        return redirect(url_for('login'))

    conn = connect_db()
    cursor = conn.cursor()

    user_id = session['user_id']

    cursor.execute("""
    SELECT customer_name,
           phone,
           email,
           address
    FROM customers
    WHERE user_id=%s
    """, (user_id,))

    customer = cursor.fetchone()

    if request.method == 'POST':

        name = request.form['name']
        phone = request.form['phone']
        email = request.form['email']
        address = request.form['address']

        cursor.execute("""
        UPDATE customers
        SET customer_name=%s,
            phone=%s,
            email=%s,
            address=%s
        WHERE user_id=%s
        """, (name, phone, email, address, user_id))

        conn.commit()

        cursor.close()
        conn.close()

        flash("✅ Profile updated successfully!")

        return redirect(url_for('profile'))

    cursor.close()
    conn.close()

    return render_template(
        "edit_profile.html",
        customer=customer
    )
if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5000, debug=True)

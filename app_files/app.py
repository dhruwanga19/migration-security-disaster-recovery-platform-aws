from flask import Flask, jsonify, render_template
import pymysql
import boto3
import json
import os

app = Flask(__name__)

def get_db_credentials():
    """Retrieve database credentials from Secrets Manager"""
    secret_name = "retrobooks/database/credentials"
    region_name = "us-east-1"
    
    client = boto3.client('secretsmanager', region_name=region_name)
    response = client.get_secret_value(SecretId=secret_name)
    return json.loads(response['SecretString'])

def get_db_connection():
    """Create database connection using credentials from Secrets Manager"""
    creds = get_db_credentials()
    return pymysql.connect(
        host=creds['host'],
        user=creds['username'],
        password=creds['password'],
        database=creds['dbname'],
        cursorclass=pymysql.cursors.DictCursor
    )

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/health')
def health():
    """Health check endpoint for ALB"""
    try:
        conn = get_db_connection()
        conn.close()
        return jsonify({"status": "healthy", "database": "connected"}), 200
    except Exception as e:
        return jsonify({"status": "unhealthy", "error": str(e)}), 500

@app.route('/api/books')
def get_books():
    """Get all books"""
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM books")
            books = cursor.fetchall()
        conn.close()
        return jsonify(books)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/books/<int:book_id>')
def get_book(book_id):
    """Get a specific book"""
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM books WHERE id = %s", (book_id,))
            book = cursor.fetchone()
        conn.close()
        if book:
            return jsonify(book)
        return jsonify({"error": "Book not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/customers')
def get_customers():
    """Get all customers"""
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, email, first_name, last_name, created_at FROM customers")
            customers = cursor.fetchall()
        conn.close()
        return jsonify(customers)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/orders')
def get_orders():
    """Get all orders with book and customer details"""
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT o.id, o.quantity, o.total_price, o.order_date,
                       c.first_name, c.last_name, c.email,
                       b.title as book_title
                FROM orders o
                JOIN customers c ON o.customer_id = c.id
                JOIN books b ON o.book_id = b.id
                ORDER BY o.order_date DESC
            """)
            orders = cursor.fetchall()
        conn.close()
        return jsonify(orders)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/stats')
def get_stats():
    """Get dashboard statistics"""
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) as count FROM books")
            books_count = cursor.fetchone()['count']
            
            cursor.execute("SELECT COUNT(*) as count FROM customers")
            customers_count = cursor.fetchone()['count']
            
            cursor.execute("SELECT COUNT(*) as count FROM orders")
            orders_count = cursor.fetchone()['count']
            
            cursor.execute("SELECT COALESCE(SUM(total_price), 0) as total FROM orders")
            total_revenue = float(cursor.fetchone()['total'])
        conn.close()
        
        return jsonify({
            "books": books_count,
            "customers": customers_count,
            "orders": orders_count,
            "revenue": total_revenue
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
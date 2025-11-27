# database/db_config.py
import os
from dotenv import load_dotenv
import psycopg2
from psycopg2 import pool

load_dotenv()


class DatabaseConfig:
    """Quản lý kết nối PostgreSQL"""

    def __init__(self):
        self.connection_pool = None
        self._initialize_pool()

    def _initialize_pool(self):
        """Tạo connection pool"""
        try:
            self.connection_pool = psycopg2.pool.SimpleConnectionPool(
                1, 20,  # min và max connections
                host=os.getenv('DB_HOST'),
                port=os.getenv('DB_PORT'),
                database=os.getenv('DB_NAME'),
                user=os.getenv('DB_USER'),
                password=os.getenv('DB_PASSWORD')
            )
            print("✅ Database connection pool created successfully!")
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            raise

    def get_connection(self):
        """Lấy connection từ pool"""
        return self.connection_pool.getconn()

    def return_connection(self, connection):
        """Trả connection về pool"""
        self.connection_pool.putconn(connection)

    def close_all_connections(self):
        """Đóng tất cả connections"""
        self.connection_pool.closeall()


# Test connection
if __name__ == "__main__":
    db = DatabaseConfig()
    conn = db.get_connection()
    print("✅ Test connection successful!")
    db.return_connection(conn)
    db.close_all_connections()

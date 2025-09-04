from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QLabel, QLineEdit, QTableWidget, 
                             QTableWidgetItem, QTabWidget, QGroupBox, 
                             QMessageBox, QFileDialog, QComboBox, QSpinBox,
                             QHeaderView, QTextEdit, QFrame, QGridLayout,
                             QDialog, QDialogButtonBox, QFormLayout, QDateEdit)
from PyQt6.QtCore import Qt, QTimer, QDate
from PyQt6.QtGui import QFont, QIcon, QPixmap, QAction, QColor
import os
from datetime import datetime
import random
import sqlite3
import pandas as pd
import re

# Mock classes for missing imports
class PharmacyDB:
    def __init__(self, db_path="pharmacy.db"):
        # Create the database directory if it doesn't exist
        db_dir = os.path.dirname(os.path.abspath(db_path))
        if db_dir:  # Only create directory if path contains a directory
            os.makedirs(db_dir, exist_ok=True)
        
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.create_tables()
        
    def create_tables(self):
        cursor = self.conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS medications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                generic_name TEXT,
                manufacturer TEXT,
                price REAL NOT NULL,
                stock_quantity INTEGER NOT NULL,
                expiry_date TEXT,
                category TEXT,
                barcode TEXT UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_id TEXT UNIQUE,
                medication_id INTEGER,
                quantity INTEGER,
                total_price REAL,
                sale_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (medication_id) REFERENCES medications (id)
            )
        ''')
        
        # Add expiry date index for faster queries
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_expiry_date ON medications(expiry_date)')
        
        self.conn.commit()
        
    def search_medications(self, search_term):
        """Search medications by name, generic name, or category"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query = '''
            SELECT * FROM medications 
            WHERE name LIKE ? OR generic_name LIKE ? OR category LIKE ? OR barcode = ?
            ORDER BY name
        '''
        search_pattern = f'%{search_term}%'
        cursor.execute(query, (search_pattern, search_pattern, search_pattern, search_term))
        
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return results
    
    def get_all_medications(self):
        """Get all medications from database"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM medications ORDER BY name')
        
        columns = [col[0] for col in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return results
    
    def get_low_stock_medications(self, threshold=10):
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM medications WHERE stock_quantity <= ?', (threshold,))
        
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def add_medication(self, name, generic_name, manufacturer, price, stock_quantity, expiry_date, category, barcode):
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO medications (name, generic_name, manufacturer, price, stock_quantity, expiry_date, category, barcode)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (name, generic_name, manufacturer, price, stock_quantity, expiry_date, category, barcode))
        self.conn.commit()
        return cursor.lastrowid
    
    def update_medication_stock(self, medication_id, quantity):
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE medications SET stock_quantity = stock_quantity - ? WHERE id = ?
        ''', (quantity, medication_id))
        self.conn.commit()
    
    def record_sale(self, transaction_id, medication_id, quantity, total_price):
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO sales (transaction_id, medication_id, quantity, total_price, sale_date)
            VALUES (?, ?, ?, ?, datetime('now'))
        ''', (transaction_id, medication_id, quantity, total_price))
        self.conn.commit()
        return cursor.lastrowid
    
    def get_sales_summary(self):
        cursor = self.conn.cursor()
        
        # Total medications
        cursor.execute('SELECT COUNT(*) FROM medications')
        total_medications = cursor.fetchone()[0]
        
        # Low stock count
        cursor.execute('SELECT COUNT(*) FROM medications WHERE stock_quantity <= 10')
        low_stock_count = cursor.fetchone()[0]
        
        # Expired medications count
        cursor.execute('SELECT COUNT(*) FROM medications WHERE expiry_date IS NOT NULL AND expiry_date < date("now")')
        expired_count = cursor.fetchone()[0] or 0
        
        # Today's sales
        cursor.execute('SELECT SUM(total_price) FROM sales WHERE date(sale_date) = date("now")')
        today_sales = cursor.fetchone()[0] or 0
        
        # Month sales
        cursor.execute('SELECT SUM(total_price) FROM sales WHERE strftime("%Y-%m", sale_date) = strftime("%Y-%m", "now")')
        month_sales = cursor.fetchone()[0] or 0
        
        return {
            'total_medications': total_medications,
            'low_stock_count': low_stock_count,
            'expired_count': expired_count,
            'today_sales': today_sales,
            'month_sales': month_sales
        }
    
    def get_all_sales(self):
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT s.*, m.name as medication_name 
            FROM sales s 
            JOIN medications m ON s.medication_id = m.id 
            ORDER BY s.sale_date DESC
        ''')
        
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def update_medication(self, medication_id, name, generic_name, manufacturer, price, stock_quantity, expiry_date, category, barcode):
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE medications 
            SET name=?, generic_name=?, manufacturer=?, price=?, stock_quantity=?, expiry_date=?, category=?, barcode=?
            WHERE id=?
        ''', (name, generic_name, manufacturer, price, stock_quantity, expiry_date, category, barcode, medication_id))
        self.conn.commit()
        return cursor.rowcount > 0
    
    def delete_medication(self, medication_id):
        cursor = self.conn.cursor()
        cursor.execute('DELETE FROM medications WHERE id=?', (medication_id,))
        self.conn.commit()
        return cursor.rowcount > 0
    
    def get_medication_by_id(self, medication_id):
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM medications WHERE id=?', (medication_id,))
        
        columns = [col[0] for col in cursor.description]
        result = cursor.fetchone()
        return dict(zip(columns, result)) if result else None
    
    def get_expired_medications(self):
        """Get all expired medications"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM medications WHERE expiry_date IS NOT NULL AND expiry_date < date("now")')
        
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_expiring_soon_medications(self, days=30):
        """Get medications expiring within the specified number of days"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM medications 
            WHERE expiry_date IS NOT NULL 
            AND expiry_date >= date("now") 
            AND expiry_date <= date("now", ?)
        ''', (f"+{days} days",))
        
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
        
    def close_connection(self):
        """Close the database connection"""
        if self.conn:
            self.conn.close()

class EditMedicationDialog(QDialog):
    def __init__(self, medication_data, parent=None):
        super().__init__(parent)
        self.medication_data = medication_data
        self.setWindowTitle("Edit Medication")
        self.setModal(True)
        self.setup_ui()
        
    def setup_ui(self):
        layout = QFormLayout(self)
        
        self.name_input = QLineEdit(self.medication_data['name'])
        self.generic_input = QLineEdit(self.medication_data['generic_name'])
        self.manufacturer_input = QLineEdit(self.medication_data.get('manufacturer', ''))
        self.price_input = QLineEdit(str(self.medication_data['price']))
        self.stock_input = QSpinBox()
        self.stock_input.setMinimum(0)
        self.stock_input.setMaximum(9999)
        self.stock_input.setValue(self.medication_data['stock_quantity'])
        
        # Expiry date input with QDateEdit
        self.expiry_input = QDateEdit()
        if self.medication_data.get('expiry_date'):
            try:
                expiry_date = QDate.fromString(self.medication_data['expiry_date'], 'yyyy-MM-dd')
                if expiry_date.isValid():
                    self.expiry_input.setDate(expiry_date)
            except:
                pass
        self.expiry_input.setCalendarPopup(True)
        self.expiry_input.setDate(QDate.currentDate().addYears(1))
        
        self.category_input = QLineEdit(self.medication_data.get('category', ''))
        self.barcode_input = QLineEdit(self.medication_data.get('barcode', ''))
        
        layout.addRow("Name:", self.name_input)
        layout.addRow("Generic Name:", self.generic_input)
        layout.addRow("Manufacturer:", self.manufacturer_input)
        layout.addRow("Price:", self.price_input)
        layout.addRow("Stock Quantity:", self.stock_input)
        layout.addRow("Expiry Date:", self.expiry_input)
        layout.addRow("Category:", self.category_input)
        layout.addRow("Barcode:", self.barcode_input)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        
        layout.addRow(buttons)
        
    def get_data(self):
        expiry_date = self.expiry_input.date().toString('yyyy-MM-dd')
        return {
            'id': self.medication_data['id'],
            'name': self.name_input.text(),
            'generic_name': self.generic_input.text(),
            'manufacturer': self.manufacturer_input.text(),
            'price': float(self.price_input.text()),
            'stock_quantity': self.stock_input.value(),
            'expiry_date': expiry_date,
            'category': self.category_input.text(),
            'barcode': self.barcode_input.text()
        }

class ExcelMedicationImporter:
    def import_from_excel(self, file_paths, db):
        """
        Import medication data from multiple Excel files into the database.
        
        Args:
            file_paths (list): List of paths to Excel files
            db (PharmacyDB): Instance of the PharmacyDB class
            
        Returns:
            tuple: (success boolean, message string)
        """
        success_count = 0
        error_messages = []
        processed_files = 0
        
        for file_path in file_paths:
            try:
                # Read the Excel file
                df = pd.read_excel(file_path)
                
                # Iterate through each row in the DataFrame
                for index, row in df.iterrows():
                    try:
                        # Extract data from the row, handling missing values
                        name = row.get('name', '')
                        generic_name = row.get('generic_name', '')
                        manufacturer = row.get('manufacturer', '')
                        
                        # Handle price conversion
                        price_str = str(row.get('price', 0)).strip()
                        price = float(price_str) if price_str else 0.0
                        
                        # Handle stock quantity conversion
                        stock_str = str(row.get('stock_quantity', 0)).strip()
                        stock_quantity = int(stock_str) if stock_str else 0
                        
                        # Handle expiry date - convert if it's a datetime object
                        expiry_date = row.get('expiry_date', '')
                        if pd.notna(expiry_date) and isinstance(expiry_date, datetime):
                            expiry_date = expiry_date.strftime('%Y-%m-%d')
                        elif pd.isna(expiry_date):
                            expiry_date = ''
                        elif isinstance(expiry_date, str):
                            # Try to parse string date
                            try:
                                parsed_date = datetime.strptime(expiry_date, '%Y-%m-%d')
                                expiry_date = parsed_date.strftime('%Y-%m-%d')
                            except ValueError:
                                # If parsing fails, keep the original string
                                pass
                        
                        category = row.get('category', '')
                        barcode = row.get('barcode', '')
                        
                        # Validate required fields
                        if not name or price <= 0:
                            error_messages.append(f"File {os.path.basename(file_path)}, Row {index+1}: Missing required fields (name or price)")
                            continue
                        
                        # Add medication to database
                        db.add_medication(
                            name=name,
                            generic_name=generic_name,
                            manufacturer=manufacturer,
                            price=price,
                            stock_quantity=stock_quantity,
                            expiry_date=expiry_date,
                            category=category,
                            barcode=barcode
                        )
                        
                        success_count += 1
                        
                    except Exception as e:
                        error_messages.append(f"File {os.path.basename(file_path)}, Row {index+1}: {str(e)}")
                        continue
                
                processed_files += 1
                
            except Exception as e:
                error_messages.append(f"Failed to read file {os.path.basename(file_path)}: {str(e)}")
                continue
        
        # Prepare return message
        if error_messages:
            message = f"Processed {processed_files} files. Imported {success_count} medications with {len(error_messages)} errors. First error: {error_messages[0]}"
            if len(error_messages) > 1:
                message += f" (and {len(error_messages)-1} more)"
        else:
            message = f"Successfully processed {processed_files} files and imported {success_count} medications"
        
        return (success_count > 0 or processed_files > 0, message)
    
    def generate_sample_excel(self, file_path):
        """
        Generate a sample Excel file with the correct format.
        
        Args:
            file_path (str): Path where to save the sample file
            
        Returns:
            tuple: (success boolean, message string)
        """
        try:
            # Create sample data
            sample_data = {
                'name': ['Aspirin', 'Paracetamol', 'Ibuprofen'],
                'generic_name': ['Acetylsalicylic acid', 'Acetaminophen', 'Ibuprofen'],
                'manufacturer': ['Bayer', 'GSK', 'Advil'],
                'price': [5.99, 4.50, 6.25],
                'stock_quantity': [100, 50, 75],
                'expiry_date': ['2024-12-31', '2025-06-30', '2024-10-15'],
                'category': ['Pain Relief', 'Pain Relief', 'Pain Relief'],
                'barcode': ['1234567890123', '2345678901234', '3456789012345']
            }
            
            # Create DataFrame
            df = pd.DataFrame(sample_data)
            
            # Save to Excel
            df.to_excel(file_path, index=False)
            
            return (True, f"Sample Excel file created at {file_path}")
            
        except Exception as e:
            return (False, f"Failed to create sample file: {str(e)}")

class PharmacyStyles:
    @staticmethod
    def get_dark_style():
        return """
            QMainWindow, QDialog, QLabel {
                background-color: #2b2b2b;
                color: #ffffff;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #555;
                border-radius: 5px;
                margin-top: 1ex;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #ffffff;
            }
            QTableWidget {
                gridline-color: #555;
                background-color: #3c3c3c;
                color: #ffffff;
                border: 1px solid #555;
            }
            QHeaderView::section {
                background-color: #454545;
                color: #ffffff;
                padding: 5px;
                border: 1px solid #555;
            }
            QLineEdit, QComboBox, QSpinBox, QDateEdit {
                background-color: #3c3c3c;
                color: #ffffff;
                border: 1px solid #555;
                padding: 5px;
                border-radius: 3px;
            }

            QPushButton.danger-button {
                background-color: #d32f2f;
                color: #ffffff;
            }
            QPushButton.danger-button:hover {
                background-color: #b71c1c;
            }
            QPushButton.danger-button:pressed {
                background-color: #7f0000;
            }

            QPushButton {
                background-color: #505050;
                color: #ffffff;
                border: 1px solid #555;
                padding: 5px 10px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #606060;
            }
            QPushButton:pressed {
                background-color: #404040;
            }
            QTabWidget::pane {
                border: 1px solid #555;
                background-color: #3c3c3c;
            }
            QTabBar::tab {
                background-color: #454545;
                color: #ffffff;
                padding: 8px 15px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background-color: #505050;
                border-bottom: 2px solid #0078D7;
            }
        """
    
    @staticmethod
    def get_light_style():
        return """
            QMainWindow, QDialog, QLabel {
                background-color: #f0f0f0;
                color: #000000;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #ccc;
                border-radius: 5px;
                margin-top: 1ex;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #000000;
            }
            QTableWidget {
                gridline-color: #ccc;
                background-color: #ffffff;
                color: #000000;
                border: 1px solid #ccc;
            }
            QHeaderView::section {
                background-color: #e0e0e0;
                color: #000000;
                padding: 5px;
                border: 1px solid #ccc;
            }
            QLineEdit, QComboBox, QSpinBox, QDateEdit {
                background-color: #ffffff;
                color: #000000;
                border: 1px solid #ccc;
                padding: 5px;
                border-radius: 3px;
            }

            QPushButton.danger-button {
                background-color: #f44336;
                color: #ffffff;
            }
            QPushButton.danger-button:hover {
                background-color: #d32f2f;
            }
            QPushButton.danger-button:pressed {
                background-color: #b71c1c;
            }

            QPushButton {
                background-color: #e0e0e0;
                color: #000000;
                border: 1px solid #ccc;
                padding: 5px 10px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #d0d0d0;
            }
            QPushButton:pressed {
                background-color: #c0c0c0;
            }
            QTabWidget::pane {
                border: 1px solid #ccc;
                background-color: #ffffff;
            }
            QTabBar::tab {
                background-color: #e0e0e0;
                color: #000000;
                padding: 8px 15px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background-color: #ffffff;
                border-bottom: 2px solid #0078D7;
            }
        """

class AddMedicationDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add New Medication")
        self.setModal(True)
        self.setup_ui()
        
    def setup_ui(self):
        layout = QFormLayout(self)
        
        self.name_input = QLineEdit()
        self.generic_input = QLineEdit()
        self.manufacturer_input = QLineEdit()
        self.price_input = QLineEdit()
        self.stock_input = QSpinBox()
        self.stock_input.setMinimum(0)
        self.stock_input.setMaximum(9999)
        self.stock_input.setValue(1)
        
        # Expiry date input with QDateEdit
        self.expiry_input = QDateEdit()
        self.expiry_input.setCalendarPopup(True)
        self.expiry_input.setDate(QDate.currentDate().addYears(1))
        
        self.category_input = QLineEdit()
        self.barcode_input = QLineEdit()
        
        layout.addRow("Name:", self.name_input)
        layout.addRow("Generic Name:", self.generic_input)
        layout.addRow("Manufacturer:", self.manufacturer_input)
        layout.addRow("Price:", self.price_input)
        layout.addRow("Stock Quantity:", self.stock_input)
        layout.addRow("Expiry Date:", self.expiry_input)
        layout.addRow("Category:", self.category_input)
        layout.addRow("Barcode:", self.barcode_input)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        
        layout.addRow(buttons)
        
    def get_data(self):
        expiry_date = self.expiry_input.date().toString('yyyy-MM-dd')
        return {
            'name': self.name_input.text(),
            'generic_name': self.generic_input.text(),
            'manufacturer': self.manufacturer_input.text(),
            'price': float(self.price_input.text()),
            'stock_quantity': self.stock_input.value(),
            'expiry_date': expiry_date,
            'category': self.category_input.text(),
            'barcode': self.barcode_input.text()
        }

class PharmacyPOSApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = PharmacyDB()
        self.excel_importer = ExcelMedicationImporter()
        self.current_transaction = []
        self.current_theme = "dark"
        
        # Try to set window icon, but continue if not found
        try:
            self.setWindowIcon(QIcon("pharmacy_icon.ico"))
        except:
            pass
        
        self.init_ui()
        self.load_data()

    def init_ui(self):
        self.setWindowTitle("Pharmacy POS System")
        self.setGeometry(100, 100, 1200, 800)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # Header
        header = QWidget()
        header_layout = QHBoxLayout(header)
        
        title = QLabel("🏥 Pharmacy POS System")
        title.setFont(QFont("Arial", 20, QFont.Weight.Bold))
        
        self.theme_switch = QPushButton("🌙 Dark Theme")
        self.theme_switch.clicked.connect(self.toggle_theme)
        self.theme_switch.setFixedWidth(120)
        
        header_layout.addWidget(title)
        header_layout.addStretch()
        header_layout.addWidget(self.theme_switch)
        
        # Dashboard stats
        stats_widget = self.create_stats_widget()
        
        # Tab widget
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        
        # Create tabs
        self.search_tab = self.create_search_tab()
        self.sales_tab = self.create_sales_tab()
        self.inventory_tab = self.create_inventory_tab()
        self.transactions_tab = self.create_transactions_tab()
        self.import_tab = self.create_import_tab()
        
        self.tabs.addTab(self.search_tab, "🔍 Search")
        self.tabs.addTab(self.sales_tab, "💰 Sales")
        self.tabs.addTab(self.inventory_tab, "📦 Inventory")
        self.tabs.addTab(self.transactions_tab, "📊 Transactions")
        self.tabs.addTab(self.import_tab, "📤 Import")
        
        # Add widgets to main layout
        main_layout.addWidget(header)
        main_layout.addWidget(stats_widget)
        main_layout.addWidget(self.tabs)
        
        # Apply dark theme by default
        self.apply_theme("dark")
        
        # Refresh timer
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh_dashboard)
        self.refresh_timer.start(30000)  # Refresh every 30 seconds
        
    def create_stats_widget(self):
        stats = QWidget()
        stats_layout = QHBoxLayout(stats)
        stats_layout.setSpacing(15)
        
        # Create stat cards
        self.medications_card = self.create_stat_card("💊 Medications", "0", "#0078D7")
        self.low_stock_card = self.create_stat_card("⚠️ Low Stock", "0", "#FFB900")
        self.expired_card = self.create_stat_card("❌ Expired", "0", "#D13438")
        self.today_sales_card = self.create_stat_card("💰 Today's Sales", "$0.00", "#107C10")
        self.month_sales_card = self.create_stat_card("📈 Month Sales", "$0.00", "#8661C5")
        
        stats_layout.addWidget(self.medications_card)
        stats_layout.addWidget(self.low_stock_card)
        stats_layout.addWidget(self.expired_card)
        stats_layout.addWidget(self.today_sales_card)
        stats_layout.addWidget(self.month_sales_card)
        
        return stats

    def create_stat_card(self, title, value, color):
        card = QFrame()
        card.setFrameStyle(QFrame.Shape.StyledPanel)
        card.setLineWidth(1)
        card.setStyleSheet(f"""
            QFrame {{
                background-color: {color};
                border-radius: 10px;
                padding: 15px;
            }}
            QLabel {{
                color: white;
                font-weight: bold;
            }}
        """)
        
        layout = QVBoxLayout(card)
        
        title_label = QLabel(title)
        title_label.setFont(QFont("Arial", 12))
        
        value_label = QLabel(value)
        value_label.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        
        layout.addWidget(title_label)
        layout.addWidget(value_label)
        
        return card
        
    def create_search_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Search box
        search_group = QGroupBox("Search Medications")
        search_layout = QVBoxLayout(search_group)
        
        search_box = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Enter medication name, generic name, category, or barcode...")
        self.search_input.returnPressed.connect(self.perform_search)
        
        search_btn = QPushButton("🔍 Search")
        search_btn.clicked.connect(self.perform_search)
        
        search_box.addWidget(self.search_input)
        search_box.addWidget(search_btn)
        
        search_layout.addLayout(search_box)
        
        # Results table
        self.search_table = QTableWidget()
        self.search_table.setColumnCount(8)
        self.search_table.setHorizontalHeaderLabels(["ID", "Name", "Generic", "Manufacturer", "Price", "Stock", "Category", "Expiry Date"])
        self.search_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        search_layout.addWidget(self.search_table)
        layout.addWidget(search_group)
        
        return tab
        
    def create_sales_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Sales interface
        sales_group = QGroupBox("Process Sale")
        sales_layout = QVBoxLayout(sales_group)
        
        # Medication selection
        selection_layout = QHBoxLayout()
        
        selection_layout.addWidget(QLabel("Select Medication:"))
        
        self.medication_combo = QComboBox()
        self.populate_medication_combo()
        selection_layout.addWidget(self.medication_combo)
        
        selection_layout.addWidget(QLabel("Quantity:"))
        self.sale_quantity = QSpinBox()
        self.sale_quantity.setMinimum(1)
        self.sale_quantity.setMaximum(100)
        self.sale_quantity.setValue(1)
        selection_layout.addWidget(self.sale_quantity)
        
        add_to_cart_btn = QPushButton("Add to Cart")
        add_to_cart_btn.clicked.connect(self.add_to_cart)
        selection_layout.addWidget(add_to_cart_btn)
        
        sales_layout.addLayout(selection_layout)
        
        # Cart table
        cart_group = QGroupBox("Shopping Cart")
        cart_layout = QVBoxLayout(cart_group)
        
        self.cart_table = QTableWidget()
        self.cart_table.setColumnCount(5)
        self.cart_table.setHorizontalHeaderLabels(["ID", "Name", "Price", "Quantity", "Total"])
        self.cart_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        cart_layout.addWidget(self.cart_table)
        
        # Total and actions
        total_layout = QHBoxLayout()
        total_layout.addWidget(QLabel("Total:"))
        self.sale_total = QLabel("$0.00")
        self.sale_total.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        total_layout.addWidget(self.sale_total)
        total_layout.addStretch()
        
        complete_sale_btn = QPushButton("Complete Sale")
        complete_sale_btn.clicked.connect(self.complete_sale)
        complete_sale_btn.setStyleSheet("background-color: #4CAF50; color: white;")
        total_layout.addWidget(complete_sale_btn)
        
        clear_cart_btn = QPushButton("Clear Cart")
        clear_cart_btn.clicked.connect(self.clear_cart)
        clear_cart_btn.setStyleSheet("background-color: #f44336; color: white;")
        total_layout.addWidget(clear_cart_btn)
        
        cart_layout.addLayout(total_layout)
        
        sales_layout.addWidget(cart_group)
        layout.addWidget(sales_group)
        
        return tab
        
    def create_inventory_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Inventory management
        inventory_group = QGroupBox("Inventory Management")
        inventory_layout = QVBoxLayout(inventory_group)
        
        # Actions
        actions_layout = QHBoxLayout()
        
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.refresh_inventory)
        actions_layout.addWidget(refresh_btn)
        
        add_btn = QPushButton("➕ Add Medication")
        add_btn.clicked.connect(self.show_add_medication_dialog)
        actions_layout.addWidget(add_btn)
        
        edit_btn = QPushButton("✏️ Edit Medication")
        edit_btn.clicked.connect(self.edit_selected_medication)
        actions_layout.addWidget(edit_btn)
        
        delete_btn = QPushButton("🗑️ Delete Medication")
        delete_btn.clicked.connect(self.delete_selected_medication)
        delete_btn.setProperty("class", "danger-button")
        actions_layout.addWidget(delete_btn)
        
        low_stock_btn = QPushButton("⚠️ Show Low Stock")
        low_stock_btn.clicked.connect(self.show_low_stock)
        actions_layout.addWidget(low_stock_btn)
        
        expired_btn = QPushButton("❌ Show Expired")
        expired_btn.clicked.connect(self.show_expired)
        actions_layout.addWidget(expired_btn)
        
        show_all_btn = QPushButton("📋 Show All")
        show_all_btn.clicked.connect(self.refresh_inventory)
        actions_layout.addWidget(show_all_btn)
        
        actions_layout.addStretch()
        
        inventory_layout.addLayout(actions_layout)
        
        # Inventory table
        self.inventory_table = QTableWidget()
        self.inventory_table.setColumnCount(8)
        self.inventory_table.setHorizontalHeaderLabels(["ID", "Name", "Generic", "Manufacturer", "Price", "Stock", "Category", "Expiry Date"])
        self.inventory_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        # Enable row selection
        self.inventory_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.inventory_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        
        inventory_layout.addWidget(self.inventory_table)
        layout.addWidget(inventory_group)
        
        return tab
        
    def create_transactions_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Transactions history
        transactions_group = QGroupBox("Sales Transactions")
        transactions_layout = QVBoxLayout(transactions_group)
        
        # Filter options
        filter_layout = QHBoxLayout()
        
        filter_layout.addWidget(QLabel("Filter by Date:"))
        
        self.date_filter_combo = QComboBox()
        self.date_filter_combo.addItems(["Today", "This Week", "This Month", "All Time"])
        filter_layout.addWidget(self.date_filter_combo)
        
        filter_btn = QPushButton("Apply Filter")
        filter_btn.clicked.connect(self.filter_transactions)
        filter_layout.addWidget(filter_btn)
        
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.refresh_transactions)
        filter_layout.addWidget(refresh_btn)
        
        filter_layout.addStretch()
        
        transactions_layout.addLayout(filter_layout)
        
        # Transactions table
        self.transactions_table = QTableWidget()
        self.transactions_table.setColumnCount(6)
        self.transactions_table.setHorizontalHeaderLabels(["ID", "Date", "Medication", "Quantity", "Price", "Total"])
        self.transactions_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        transactions_layout.addWidget(self.transactions_table)
        layout.addWidget(transactions_group)
        
        return tab
        
    def create_import_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        import_group = QGroupBox("Import Medications from Excel")
        import_layout = QVBoxLayout(import_group)
        
        # File selection
        file_layout = QHBoxLayout()
        self.file_path_input = QLineEdit()
        self.file_path_input.setPlaceholderText("Select Excel file(s)...")
        
        browse_btn = QPushButton("📁 Browse Files")
        browse_btn.clicked.connect(self.browse_files)
        
        file_layout.addWidget(self.file_path_input)
        file_layout.addWidget(browse_btn)
        
        import_layout.addLayout(file_layout)
        
        # Import button
        import_btn = QPushButton("📤 Import Medications")
        import_btn.clicked.connect(self.import_medications)
        import_btn.setStyleSheet("background-color: #4CAF50; color: white;")
        
        import_layout.addWidget(import_btn)
        
        # Generate sample button
        sample_btn = QPushButton("📋 Generate Sample Excel")
        sample_btn.clicked.connect(self.generate_sample_excel)
        
        import_layout.addWidget(sample_btn)
        
        # Status message
        self.import_status = QLabel()
        self.import_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        import_layout.addWidget(self.import_status)
        
        layout.addWidget(import_group)
        
        return tab
        
    def browse_files(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "Select Excel Files", "", "Excel Files (*.xlsx *.xls)"
        )
        if file_paths:
            self.file_path_input.setText("; ".join(file_paths))
            
    def import_medications(self):
        file_paths_text = self.file_path_input.text()
        if not file_paths_text:
            QMessageBox.warning(self, "Warning", "Please select at least one Excel file first.")
            return
            
        file_paths = [fp.strip() for fp in file_paths_text.split(';') if fp.strip()]
        
        # Check if all files exist
        missing_files = []
        for file_path in file_paths:
            if not os.path.exists(file_path):
                missing_files.append(file_path)
                
        if missing_files:
            QMessageBox.critical(self, "Error", f"File(s) not found: {', '.join(missing_files)}")
            return
            
        # Confirm import
        reply = QMessageBox.question(
            self, "Confirm Import", 
            f"Are you sure you want to import medications from {len(file_paths)} file(s)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return
            
        success, message = self.excel_importer.import_from_excel(file_paths, self.db)
        
        if success:
            QMessageBox.information(self, "Success", message)
            self.import_status.setText("✅ " + message)
            self.load_data()
            self.refresh_inventory()
            self.populate_medication_combo()
        else:
            QMessageBox.critical(self, "Error", message)
            self.import_status.setText("❌ " + message)
            
    def generate_sample_excel(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Sample Excel File", "sample_medications.xlsx", "Excel Files (*.xlsx)"
        )
        if file_path:
            success, message = self.excel_importer.generate_sample_excel(file_path)
            if success:
                QMessageBox.information(self, "Success", message)
            else:
                QMessageBox.critical(self, "Error", message)
                
    def perform_search(self):
        search_term = self.search_input.text().strip()
        if not search_term:
            QMessageBox.warning(self, "Warning", "Please enter a search term.")
            return
            
        results = self.db.search_medications(search_term)
        self.display_search_results(results)
        
    def display_search_results(self, results):
        self.search_table.setRowCount(len(results))
        
        for row, med in enumerate(results):
            self.search_table.setItem(row, 0, QTableWidgetItem(str(med['id'])))
            self.search_table.setItem(row, 1, QTableWidgetItem(med['name']))
            self.search_table.setItem(row, 2, QTableWidgetItem(med['generic_name']))
            self.search_table.setItem(row, 3, QTableWidgetItem(med.get('manufacturer', '')))
            self.search_table.setItem(row, 4, QTableWidgetItem(f"${med['price']:.2f}"))
            self.search_table.setItem(row, 5, QTableWidgetItem(str(med['stock_quantity'])))
            self.search_table.setItem(row, 6, QTableWidgetItem(med.get('category', '')))
            self.search_table.setItem(row, 7, QTableWidgetItem(med.get('expiry_date', '')))
            
    def populate_medication_combo(self):
        self.medication_combo.clear()
        medications = self.db.get_all_medications()
        for med in medications:
            # Only show medications with stock
            if med['stock_quantity'] > 0:
                self.medication_combo.addItem(f"{med['name']} ({med['generic_name']}) - Stock: {med['stock_quantity']}", med['id'])
                
    def add_to_cart(self):
        if self.medication_combo.currentIndex() == -1:
            QMessageBox.warning(self, "Warning", "Please select a medication first.")
            return
            
        medication_id = self.medication_combo.currentData()
        quantity = self.sale_quantity.value()
        
        # Get medication details
        medication = self.db.get_medication_by_id(medication_id)
        
        if not medication:
            QMessageBox.critical(self, "Error", "Selected medication not found.")
            return
            
        if quantity > medication['stock_quantity']:
            QMessageBox.warning(self, "Warning", f"Not enough stock. Only {medication['stock_quantity']} available.")
            return
            
        # Check if already in cart
        for item in self.current_transaction:
            if item['id'] == medication_id:
                new_quantity = item['quantity'] + quantity
                if new_quantity > medication['stock_quantity']:
                    QMessageBox.warning(self, "Warning", f"Not enough stock. Only {medication['stock_quantity']} available.")
                    return
                item['quantity'] = new_quantity
                self.update_cart_display()
                return
                
        # Add to cart
        self.current_transaction.append({
            'id': medication_id,
            'name': medication['name'],
            'price': medication['price'],
            'quantity': quantity
        })
        
        self.update_cart_display()
        
    def update_cart_display(self):
        self.cart_table.setRowCount(len(self.current_transaction))
        total = 0
        
        for row, item in enumerate(self.current_transaction):
            item_total = item['price'] * item['quantity']
            total += item_total
            
            self.cart_table.setItem(row, 0, QTableWidgetItem(str(item['id'])))
            self.cart_table.setItem(row, 1, QTableWidgetItem(item['name']))
            self.cart_table.setItem(row, 2, QTableWidgetItem(f"${item['price']:.2f}"))
            self.cart_table.setItem(row, 3, QTableWidgetItem(str(item['quantity'])))
            self.cart_table.setItem(row, 4, QTableWidgetItem(f"${item_total:.2f}"))
            
        self.sale_total.setText(f"${total:.2f}")
        
    def clear_cart(self):
        self.current_transaction = []
        self.update_cart_display()
        
    def complete_sale(self):
        if not self.current_transaction:
            QMessageBox.warning(self, "Warning", "Cart is empty. Add items first.")
            return
            
        # Generate a unique transaction ID
        transaction_id = f"TXN{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        # Process each item in the transaction
        for item in self.current_transaction:
            self.db.update_medication_stock(item['id'], item['quantity'])
            total_price = item['price'] * item['quantity']
            self.db.record_sale(transaction_id, item['id'], item['quantity'], total_price)
            
        QMessageBox.information(self, "Success", f"Sale completed successfully! Transaction ID: {transaction_id}\nTotal: ${self.sale_total.text()}")
        
        # Clear cart and update displays
        self.current_transaction = []
        self.update_cart_display()
        self.load_data()
        self.refresh_inventory()
        self.populate_medication_combo()
        
    def refresh_inventory(self):
        medications = self.db.get_all_medications()
        self.display_inventory(medications)
        
    def display_inventory(self, medications):
        self.inventory_table.setRowCount(len(medications))
        
        for row, med in enumerate(medications):
            self.inventory_table.setItem(row, 0, QTableWidgetItem(str(med['id'])))
            self.inventory_table.setItem(row, 1, QTableWidgetItem(med['name']))
            self.inventory_table.setItem(row, 2, QTableWidgetItem(med['generic_name']))
            self.inventory_table.setItem(row, 3, QTableWidgetItem(med.get('manufacturer', '')))
            self.inventory_table.setItem(row, 4, QTableWidgetItem(f"${med['price']:.2f}"))
            
            # Color code low stock items
            stock_item = QTableWidgetItem(str(med['stock_quantity']))
            if med['stock_quantity'] <= 5:
                stock_item.setBackground(QColor(255, 0, 0))  # Red
                stock_item.setForeground(QColor(255, 255, 255))  # White
            elif med['stock_quantity'] <= 10:
                stock_item.setBackground(QColor(255, 165, 0))  # Orange
            elif med['stock_quantity'] <= 20:
                stock_item.setBackground(QColor(255, 255, 0))  # Yellow
            self.inventory_table.setItem(row, 5, stock_item)
            
            self.inventory_table.setItem(row, 6, QTableWidgetItem(med.get('category', '')))
            
            # Color code expired items
            expiry_item = QTableWidgetItem(med.get('expiry_date', ''))
            if med.get('expiry_date'):
                try:
                    expiry_date = datetime.strptime(med['expiry_date'], '%Y-%m-%d').date()
                    if expiry_date < datetime.now().date():
                        expiry_item.setBackground(QColor(255, 0, 0))  # Red
                        expiry_item.setForeground(QColor(255, 255, 255))  # White
                    elif expiry_date <= datetime.now().date().replace(day=1):  # Expiring this month
                        expiry_item.setBackground(QColor(255, 165, 0))  # Orange
                except ValueError:
                    pass
            self.inventory_table.setItem(row, 7, expiry_item)
        
    def show_low_stock(self):
        low_stock = self.db.get_low_stock_medications()
        self.display_inventory(low_stock)
        
    def show_expired(self):
        expired = self.db.get_expired_medications()
        self.display_inventory(expired)
        
    def refresh_transactions(self):
        sales = self.db.get_all_sales()
        self.display_transactions(sales)
        
    def display_transactions(self, sales):
        self.transactions_table.setRowCount(len(sales))
        
        for row, sale in enumerate(sales):
            self.transactions_table.setItem(row, 0, QTableWidgetItem(str(sale['id'])))
            self.transactions_table.setItem(row, 1, QTableWidgetItem(sale['sale_date']))
            self.transactions_table.setItem(row, 2, QTableWidgetItem(sale['medication_name']))
            self.transactions_table.setItem(row, 3, QTableWidgetItem(str(sale['quantity'])))
            self.transactions_table.setItem(row, 4, QTableWidgetItem(f"${sale['total_price']/sale['quantity']:.2f}"))
            self.transactions_table.setItem(row, 5, QTableWidgetItem(f"${sale['total_price']:.2f}"))
            
    def filter_transactions(self):
        # This would filter transactions based on the selected date range
        # For simplicity, we'll just refresh all transactions
        self.refresh_transactions()
        
    def show_add_medication_dialog(self):
        dialog = AddMedicationDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()
            try:
                self.db.add_medication(
                    data['name'], data['generic_name'], data['manufacturer'], data['price'],
                    data['stock_quantity'], data['expiry_date'], data['category'], data['barcode']
                )
                QMessageBox.information(self, "Success", "Medication added successfully!")
                self.refresh_inventory()
                self.populate_medication_combo()
                self.load_data()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to add medication: {str(e)}")
                
    def edit_selected_medication(self):
        selected_row = self.inventory_table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "Warning", "Please select a medication to edit.")
            return
        
        medication_id = int(self.inventory_table.item(selected_row, 0).text())
        medication = self.db.get_medication_by_id(medication_id)
        
        if not medication:
            QMessageBox.critical(self, "Error", "Selected medication not found.")
            return
        
        dialog = EditMedicationDialog(medication, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()
            try:
                success = self.db.update_medication(
                    data['id'], data['name'], data['generic_name'], data['manufacturer'], 
                    data['price'], data['stock_quantity'], data['expiry_date'], 
                    data['category'], data['barcode']
                )
                if success:
                    QMessageBox.information(self, "Success", "Medication updated successfully!")
                    self.refresh_inventory()
                    self.populate_medication_combo()
                    self.load_data()
                else:
                    QMessageBox.critical(self, "Error", "Failed to update medication.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to update medication: {str(e)}")

    def delete_selected_medication(self):
        selected_row = self.inventory_table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "Warning", "Please select a medication to delete.")
            return
        
        medication_id = int(self.inventory_table.item(selected_row, 0).text())
        medication_name = self.inventory_table.item(selected_row, 1).text()
        
        reply = QMessageBox.question(
            self, "Confirm Delete", 
            f"Are you sure you want to delete '{medication_name}'? This action cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                success = self.db.delete_medication(medication_id)
                if success:
                    QMessageBox.information(self, "Success", "Medication deleted successfully!")
                    self.refresh_inventory()
                    self.populate_medication_combo()
                    self.load_data()
                else:
                    QMessageBox.critical(self, "Error", "Failed to delete medication.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to delete medication: {str(e)}")
                
    def load_data(self):
        # Load dashboard statistics
        stats = self.db.get_sales_summary()
        
        # Update stat cards
        self.medications_card.layout().itemAt(1).widget().setText(str(stats['total_medications']))
        self.low_stock_card.layout().itemAt(1).widget().setText(str(stats['low_stock_count']))
        self.expired_card.layout().itemAt(1).widget().setText(str(stats['expired_count']))
        self.today_sales_card.layout().itemAt(1).widget().setText(f"${stats['today_sales']:.2f}")
        self.month_sales_card.layout().itemAt(1).widget().setText(f"${stats['month_sales']:.2f}")
        
        # Refresh inventory and transactions
        self.refresh_inventory()
        self.refresh_transactions()
        
    def refresh_dashboard(self):
        self.load_data()
        
    def toggle_theme(self):
        if self.current_theme == "dark":
            self.apply_theme("light")
            self.theme_switch.setText("☀️ Light Theme")
            self.current_theme = "light"
            
        else:
            self.apply_theme("dark")
            self.theme_switch.setText("🌙 Dark Theme")
            self.current_theme = "dark"

            
    def apply_theme(self, theme):
        if theme == "dark":
            self.setStyleSheet(PharmacyStyles.get_dark_style())
            
        else:
            self.setStyleSheet(PharmacyStyles.get_light_style())
            


if __name__ == "__main__":
    import sys
    from PyQt6.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    window = PharmacyPOSApp()
    window.show()
    sys.exit(app.exec())
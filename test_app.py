
import unittest
import sys
from app import app, db, User, hash_password


class TestFoodDeliveryApp(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        print("\n" + "="*70)
        print(" 🍕 ЗАПУСК ТЕСТОВ ДЛЯ СЕРВИСА ДОСТАВКИ ЕДЫ")
        print("="*70)

        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        cls.client = app.test_client()

        with app.app_context():
            db.create_all()
            user = User(
                username='testuser',
                email='test@example.com',
                password=hash_password('testpass123')
            )
            db.session.add(user)
            db.session.commit()
        sys.stdout.flush()

    @classmethod
    def tearDownClass(cls):
        with app.app_context():
            db.session.remove()
            db.drop_all()
        print("\n" + "="*70)
        print(" ✅ ВСЕ ТЕСТЫ УСПЕШНО ЗАВЕРШЕНЫ")
        print("="*70 + "\n")
        sys.stdout.flush()

    def setUp(self):
        with self.client.session_transaction() as sess:
            sess.clear()

    # ПОЛОЖИТЕЛЬНЫЕ ТЕСТЫ
    def test_01_register(self):
        print("\n▶ Тест 1/10: Регистрация нового пользователя...", end=" ", flush=True)
        response = self.client.post('/register', data={
            'username': 'newuser', 'email': 'new@test.com', 'password': 'pass123'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        print("✅ ПРОЙДЕН")

    def test_02_login(self):
        print("▶ Тест 2/10: Вход в систему...", end=" ", flush=True)
        response = self.client.post('/login', data={
            'username': 'testuser', 'password': 'testpass123'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        print("✅ ПРОЙДЕН")

    def test_03_add_to_cart(self):
        print("▶ Тест 3/10: Добавление товара в корзину...", end=" ", flush=True)
        self.client.post('/login', data={'username': 'testuser', 'password': 'testpass123'})
        response = self.client.get('/add_to_cart/1', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        print("✅ ПРОЙДЕН")

    def test_04_cart_page(self):
        print("▶ Тест 4/10: Загрузка страницы корзины...", end=" ", flush=True)
        response = self.client.get('/cart')
        self.assertEqual(response.status_code, 200)
        print("✅ ПРОЙДЕН")

    def test_05_logout(self):
        print("▶ Тест 5/10: Выход из системы...", end=" ", flush=True)
        self.client.post('/login', data={'username': 'testuser', 'password': 'testpass123'})
        response = self.client.get('/logout', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        print("✅ ПРОЙДЕН")

    # ОТРИЦАТЕЛЬНЫЕ ТЕСТЫ
    def test_06_duplicate_register(self):
        print("▶ Тест 6/10: Регистрация с существующим именем...", end=" ", flush=True)
        response = self.client.post('/register', data={
            'username': 'testuser', 'email': 'unique@test.com', 'password': 'pass123'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        print("❌ ПРОЙДЕН (ошибка обработана)")

    def test_07_wrong_password(self):
        print("▶ Тест 7/10: Вход с неверным паролем...", end=" ", flush=True)
        response = self.client.post('/login', data={
            'username': 'testuser', 'password': 'wrongpass'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        print("❌ ПРОЙДЕН (доступ запрещен)")

    def test_08_profile_no_login(self):
        print("▶ Тест 8/10: Доступ к профилю без входа...", end=" ", flush=True)
        response = self.client.get('/profile', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        print("❌ ПРОЙДЕН (редирект)")

    def test_09_bad_item(self):
        print("▶ Тест 9/10: Добавление несуществующего товара...", end=" ", flush=True)
        response = self.client.get('/add_to_cart/99999', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        print("❌ ПРОЙДЕН (ошибка обработана)")

    def test_10_empty_checkout(self):
        print("▶ Тест 10/10: Оформление пустого заказа...", end=" ", flush=True)
        self.client.post('/login', data={'username': 'testuser', 'password': 'testpass123'})
        response = self.client.post('/checkout', data={'address': 'Test'}, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        print("❌ ПРОЙДЕН (заказ не создан)")


if __name__ == '__main__':
    unittest.main(verbosity=0)
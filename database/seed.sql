INSERT OR IGNORE INTO categories(name, description) VALUES
('Consolas', 'Consolas actuales y retro'),
('Mandos y controles', 'Controles originales y compatibles'),
('Accesorios', 'Cables, cargadores, audífonos y adaptadores');

INSERT OR IGNORE INTO platforms(name, generation) VALUES
('PlayStation 5', 'Actual'),
('PlayStation 4', 'Anterior'),
('PlayStation 2', 'Retro'),
('Xbox Series X|S', 'Actual'),
('Xbox One', 'Anterior'),
('Nintendo Switch', 'Actual'),
('Nintendo 64', 'Retro'),
('Super Nintendo', 'Retro'),
('Sega Genesis', 'Retro');

-- Productos de demostración. El inventario real se administra desde el panel.
INSERT INTO products(name, description, brand, category_id, condition, price, stock, image_url)
SELECT 'Consola Nintendo 64', 'Consola retro para coleccionistas. Verifica estado y accesorios incluidos.', 'Nintendo',
       id, 'Usado', 450000, 3, ''
FROM categories WHERE name='Consolas'
AND NOT EXISTS (SELECT 1 FROM products WHERE name='Consola Nintendo 64');

INSERT INTO products(name, description, brand, category_id, condition, price, stock, image_url)
SELECT 'Control inalámbrico PS5', 'Mando inalámbrico para PlayStation 5.', 'Sony',
       id, 'Nuevo', 279900, 10, ''
FROM categories WHERE name='Mandos y controles'
AND NOT EXISTS (SELECT 1 FROM products WHERE name='Control inalámbrico PS5');

INSERT INTO products(name, description, brand, category_id, condition, price, stock, image_url)
SELECT 'Audífonos gamer', 'Audífonos para sesiones de juego. Confirma compatibilidad según conexión.', 'Genérico',
       id, 'Nuevo', 89900, 12, ''
FROM categories WHERE name='Accesorios'
AND NOT EXISTS (SELECT 1 FROM products WHERE name='Audífonos gamer');

INSERT OR IGNORE INTO product_compatibility(product_id, platform_id)
SELECT p.id, pl.id FROM products p, platforms pl
WHERE p.name='Control inalámbrico PS5' AND pl.name='PlayStation 5';

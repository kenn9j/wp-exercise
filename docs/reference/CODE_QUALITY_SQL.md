# SQL Code Quality Guidelines

## SQL Development Standards

These guidelines apply to SQL code across PostgreSQL, SQLite, and other SQL databases, emphasizing readability, performance, and maintainability.

## Formatting and Style

### Use Consistent Formatting

```sql
-- ✅ Good: Clear, readable formatting
SELECT 
    u.id,
    u.email,
    u.name,
    u.created_at,
    COUNT(o.id) AS order_count,
    SUM(o.total) AS total_spent
FROM users u
LEFT JOIN orders o ON o.user_id = u.id
WHERE 
    u.is_active = TRUE
    AND u.deleted_at IS NULL
    AND u.created_at > '2024-01-01'
GROUP BY 
    u.id,
    u.email,
    u.name,
    u.created_at
HAVING COUNT(o.id) > 5
ORDER BY total_spent DESC
LIMIT 100;

-- ❌ Bad: Unreadable formatting
SELECT u.id,u.email,u.name,u.created_at,COUNT(o.id) AS order_count,SUM(o.total) AS total_spent FROM users u LEFT JOIN orders o ON o.user_id=u.id WHERE u.is_active=TRUE AND u.deleted_at IS NULL AND u.created_at>'2024-01-01' GROUP BY u.id,u.email,u.name,u.created_at HAVING COUNT(o.id)>5 ORDER BY total_spent DESC LIMIT 100;
```

### Capitalization Convention

```sql
-- ✅ Good: Uppercase keywords, lowercase identifiers
SELECT 
    user_id,
    email,
    COUNT(*) AS total_orders
FROM orders
WHERE status = 'completed'
GROUP BY user_id, email;

-- ⚠️ Also acceptable: All lowercase (be consistent)
select 
    user_id,
    email,
    count(*) as total_orders
from orders
where status = 'completed'
group by user_id, email;

-- ❌ Bad: Inconsistent capitalization
Select user_id, Email, COUNT(*) as total_orders
From ORDERS
where Status = 'completed'
GROUP by user_id, email;
```

### Indentation

```sql
-- ✅ Good: Clear indentation
SELECT 
    o.id,
    o.total,
    u.name,
    CASE 
        WHEN o.total > 1000 THEN 'high'
        WHEN o.total > 100 THEN 'medium'
        ELSE 'low'
    END AS value_category
FROM orders o
INNER JOIN users u ON u.id = o.user_id
WHERE 
    o.status IN ('completed', 'shipped')
    AND o.created_at > CURRENT_DATE - INTERVAL '30 days'
    AND (
        o.total > 100
        OR u.is_premium = TRUE
    );
```

## Query Organization

### One Query Per File for Complex Queries

```sql
-- queries/get_active_users_with_orders.sql

-- Get active users with their order statistics
-- Parameters:
--   $1 (timestamp): Start date for order filtering
--   $2 (integer): Minimum order count
--   $3 (integer): Result limit
SELECT 
    u.id,
    u.email,
    u.name,
    u.created_at,
    COUNT(o.id) AS order_count,
    SUM(o.total) AS total_spent,
    MAX(o.created_at) AS last_order_date
FROM users u
LEFT JOIN orders o 
    ON o.user_id = u.id 
    AND o.created_at > $1
WHERE 
    u.is_active = TRUE
    AND u.deleted_at IS NULL
GROUP BY 
    u.id,
    u.email,
    u.name,
    u.created_at
HAVING COUNT(o.id) >= $2
ORDER BY total_spent DESC NULLS LAST
LIMIT $3;
```

### Add Comments for Complex Logic

```sql
-- ✅ Good: Comments explain business logic
SELECT 
    u.id,
    u.email,
    -- Calculate user lifetime value as sum of all completed orders
    COALESCE(SUM(
        CASE 
            WHEN o.status = 'completed' THEN o.total
            ELSE 0
        END
    ), 0) AS lifetime_value,
    -- Flag users who haven't ordered in 90 days as at-risk
    CASE 
        WHEN MAX(o.created_at) < CURRENT_DATE - INTERVAL '90 days' 
        THEN TRUE
        ELSE FALSE
    END AS is_at_risk
FROM users u
LEFT JOIN orders o ON o.user_id = u.id
GROUP BY u.id, u.email;
```

## Joins

### Be Explicit About Join Types

```sql
-- ✅ Good: Explicit INNER JOIN
SELECT 
    u.name,
    o.total
FROM users u
INNER JOIN orders o ON o.user_id = u.id;

-- ❌ Bad: Implicit join (old style)
SELECT 
    u.name,
    o.total
FROM users u, orders o
WHERE o.user_id = u.id;
```

### Order Joins Logically

```sql
-- ✅ Good: Logical join order (main table first)
SELECT 
    o.id AS order_id,
    o.total,
    u.name AS customer_name,
    p.name AS product_name,
    s.address AS shipping_address
FROM orders o
INNER JOIN users u ON u.id = o.user_id
INNER JOIN order_items oi ON oi.order_id = o.id
INNER JOIN products p ON p.id = oi.product_id
LEFT JOIN shipping_addresses s ON s.id = o.shipping_address_id
WHERE o.created_at > '2024-01-01';
```

### Use Table Aliases Consistently

```sql
-- ✅ Good: Short, meaningful aliases
SELECT 
    u.name,
    o.total,
    oi.quantity,
    p.name AS product_name
FROM users u
INNER JOIN orders o ON o.user_id = u.id
INNER JOIN order_items oi ON oi.order_id = o.id
INNER JOIN products p ON p.id = oi.product_id;

-- ❌ Bad: No aliases or unclear aliases
SELECT 
    users.name,
    orders.total,
    order_items.quantity,
    products.name
FROM users
INNER JOIN orders ON orders.user_id = users.id
INNER JOIN order_items ON order_items.order_id = orders.id
INNER JOIN products ON products.id = order_items.product_id;
```

## Performance

### Use Indexes Wisely

```sql
-- ✅ Good: Index on frequently queried columns
CREATE INDEX idx_orders_user_id_created_at 
ON orders (user_id, created_at DESC);

CREATE INDEX idx_users_email 
ON users (email) 
WHERE deleted_at IS NULL;  -- Partial index

-- ✅ Good: Composite index for common query patterns
CREATE INDEX idx_orders_status_created 
ON orders (status, created_at)
WHERE status IN ('pending', 'processing');
```

### Avoid SELECT *

```sql
-- ✅ Good: Select only needed columns
SELECT 
    id,
    email,
    name
FROM users
WHERE is_active = TRUE;

-- ❌ Bad: Selecting all columns
SELECT * 
FROM users
WHERE is_active = TRUE;
```

### Use EXISTS Instead of IN for Subqueries

```sql
-- ✅ Good: EXISTS (better performance for large subqueries)
SELECT u.id, u.email
FROM users u
WHERE EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.user_id = u.id
    AND o.status = 'completed'
);

-- ⚠️ Less efficient for large datasets
SELECT u.id, u.email
FROM users u
WHERE u.id IN (
    SELECT user_id
    FROM orders
    WHERE status = 'completed'
);
```

### Limit Result Sets

```sql
-- ✅ Good: Always use LIMIT for potentially large results
SELECT 
    id,
    email,
    created_at
FROM users
WHERE is_active = TRUE
ORDER BY created_at DESC
LIMIT 1000;

-- ✅ Good: Pagination with OFFSET
SELECT 
    id,
    email,
    created_at
FROM users
WHERE is_active = TRUE
ORDER BY created_at DESC
LIMIT 100 OFFSET 200;
```

## CTEs (Common Table Expressions)

### Use CTEs for Readability

```sql
-- ✅ Good: CTEs make complex queries readable
WITH active_users AS (
    SELECT 
        id,
        email,
        name
    FROM users
    WHERE is_active = TRUE
    AND deleted_at IS NULL
),
user_orders AS (
    SELECT 
        user_id,
        COUNT(*) AS order_count,
        SUM(total) AS total_spent
    FROM orders
    WHERE status = 'completed'
    GROUP BY user_id
)
SELECT 
    au.id,
    au.email,
    au.name,
    COALESCE(uo.order_count, 0) AS order_count,
    COALESCE(uo.total_spent, 0) AS total_spent
FROM active_users au
LEFT JOIN user_orders uo ON uo.user_id = au.id
ORDER BY uo.total_spent DESC NULLS LAST;

-- ❌ Bad: Nested subqueries (hard to read)
SELECT 
    u.id,
    u.email,
    u.name,
    COALESCE(
        (SELECT COUNT(*) FROM orders o WHERE o.user_id = u.id AND o.status = 'completed'),
        0
    ) AS order_count,
    COALESCE(
        (SELECT SUM(total) FROM orders o WHERE o.user_id = u.id AND o.status = 'completed'),
        0
    ) AS total_spent
FROM users u
WHERE u.is_active = TRUE AND u.deleted_at IS NULL;
```

### Recursive CTEs

```sql
-- ✅ Good: Recursive CTE for hierarchical data
WITH RECURSIVE category_tree AS (
    -- Base case: root categories
    SELECT 
        id,
        name,
        parent_id,
        0 AS depth,
        ARRAY[id] AS path
    FROM categories
    WHERE parent_id IS NULL
    
    UNION ALL
    
    -- Recursive case: child categories
    SELECT 
        c.id,
        c.name,
        c.parent_id,
        ct.depth + 1,
        ct.path || c.id
    FROM categories c
    INNER JOIN category_tree ct ON ct.id = c.parent_id
    WHERE ct.depth < 10  -- Prevent infinite recursion
)
SELECT 
    id,
    name,
    depth,
    REPEAT('  ', depth) || name AS indented_name
FROM category_tree
ORDER BY path;
```

## Window Functions

### Use Window Functions Appropriately

```sql
-- ✅ Good: Window functions for analytics
SELECT 
    user_id,
    order_date,
    total,
    -- Running total
    SUM(total) OVER (
        PARTITION BY user_id 
        ORDER BY order_date
    ) AS running_total,
    -- Rank orders by total within user
    RANK() OVER (
        PARTITION BY user_id 
        ORDER BY total DESC
    ) AS order_rank,
    -- Compare to previous order
    LAG(total) OVER (
        PARTITION BY user_id 
        ORDER BY order_date
    ) AS previous_order_total
FROM orders
WHERE status = 'completed';
```

## Transactions

### Wrap Related Operations in Transactions

```sql
-- ✅ Good: Explicit transaction boundaries
BEGIN;

-- Update inventory
UPDATE products
SET stock = stock - 1
WHERE id = 'product-123'
AND stock > 0;

-- Create order
INSERT INTO orders (id, user_id, total, created_at)
VALUES ('order-456', 'user-789', 99.99, NOW());

-- Create order items
INSERT INTO order_items (order_id, product_id, quantity, price)
VALUES ('order-456', 'product-123', 1, 99.99);

COMMIT;

-- Use ROLLBACK on error to undo changes
```

### Handle Concurrency

```sql
-- ✅ Good: Use row-level locking for concurrent updates
BEGIN;

SELECT stock
FROM products
WHERE id = 'product-123'
FOR UPDATE;  -- Lock the row

-- Check stock level and update
UPDATE products
SET stock = stock - 1
WHERE id = 'product-123'
AND stock > 0;

COMMIT;
```

## Schema Design

### Use Appropriate Data Types

```sql
-- ✅ Good: Appropriate data types
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    age INTEGER CHECK (age >= 0 AND age <= 150),
    balance NUMERIC(10, 2) NOT NULL DEFAULT 0,  -- Use NUMERIC for money
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    metadata JSONB,  -- Use JSONB for flexible data
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- ❌ Bad: Inappropriate types
CREATE TABLE users (
    id VARCHAR(50),  -- Should be UUID or BIGINT
    email TEXT,      -- Should be VARCHAR with length limit
    age TEXT,        -- Should be INTEGER
    balance FLOAT,   -- Should be NUMERIC for money (precision issues)
    is_active VARCHAR(5),  -- Should be BOOLEAN
    created_at VARCHAR(50)  -- Should be TIMESTAMP
);
```

### Add Constraints

```sql
-- ✅ Good: Proper constraints
CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    total NUMERIC(10, 2) NOT NULL CHECK (total >= 0),
    status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    
    -- Foreign key
    CONSTRAINT fk_orders_user
        FOREIGN KEY (user_id)
        REFERENCES users (id)
        ON DELETE RESTRICT,
    
    -- Check constraint
    CONSTRAINT chk_orders_status
        CHECK (status IN ('pending', 'processing', 'completed', 'cancelled'))
);

-- ✅ Good: Add indexes
CREATE INDEX idx_orders_user_id ON orders (user_id);
CREATE INDEX idx_orders_status_created ON orders (status, created_at);
```

## Migrations

### Write Reversible Migrations

```sql
-- migrations/001_create_users_table.up.sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_users_email ON users (email);

-- migrations/001_create_users_table.down.sql
DROP TABLE IF EXISTS users;
```

### Add Columns Safely

```sql
-- ✅ Good: Add nullable column or with default
ALTER TABLE users
ADD COLUMN phone VARCHAR(20);

-- Or with default
ALTER TABLE users
ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT FALSE;

-- ❌ Risky: Adding NOT NULL without default on existing table
ALTER TABLE users
ADD COLUMN required_field VARCHAR(255) NOT NULL;
-- This fails if table has data!
```

## Common Patterns

### Soft Deletes

```sql
-- ✅ Good: Soft delete pattern
ALTER TABLE users
ADD COLUMN deleted_at TIMESTAMP WITH TIME ZONE;

-- Query active users
SELECT *
FROM users
WHERE deleted_at IS NULL;

-- Index for better performance
CREATE INDEX idx_users_deleted_at 
ON users (deleted_at) 
WHERE deleted_at IS NULL;

-- Soft delete a user
UPDATE users
SET deleted_at = NOW()
WHERE id = 'user-123';
```

### Timestamps

```sql
-- ✅ Good: Automatic timestamp updates
CREATE TABLE posts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(255) NOT NULL,
    content TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Trigger to update updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_posts_updated_at
    BEFORE UPDATE ON posts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
```

### Pagination

```sql
-- ✅ Good: Cursor-based pagination (better for large datasets)
SELECT 
    id,
    email,
    name,
    created_at
FROM users
WHERE 
    created_at < '2024-01-01 00:00:00'  -- cursor
    AND deleted_at IS NULL
ORDER BY created_at DESC
LIMIT 100;

-- ✅ Good: Offset pagination (simpler, but slower for large offsets)
SELECT 
    id,
    email,
    name
FROM users
WHERE deleted_at IS NULL
ORDER BY created_at DESC
LIMIT 100 OFFSET 200;
```

## Anti-Patterns

### Avoid These

```sql
-- ❌ Bad: N+1 queries (do this in application, not SQL)
-- Instead of one query, avoid multiple round trips

-- ❌ Bad: Magic numbers without explanation
SELECT *
FROM orders
WHERE total > 1000  -- What does 1000 mean?
AND status = 2;     -- What status is 2?

-- ✅ Good: Use named constants or comments
SELECT *
FROM orders
WHERE total > 1000  -- Threshold for high-value orders
AND status = 'completed';

-- ❌ Bad: Using OR with different columns (hard to optimize)
SELECT *
FROM users
WHERE email = 'test@example.com'
OR name = 'Test User';

-- ✅ Better: Separate queries or UNION
SELECT * FROM users WHERE email = 'test@example.com'
UNION
SELECT * FROM users WHERE name = 'Test User';

-- ❌ Bad: Functions on indexed columns (prevents index use)
SELECT *
FROM users
WHERE LOWER(email) = 'test@example.com';

-- ✅ Good: Use functional index or store normalized
CREATE INDEX idx_users_email_lower ON users (LOWER(email));
-- Or normalize on insert/update
```

## Testing

### Write Tests for Complex Queries

```sql
-- test/queries/test_get_active_users.sql

-- Setup test data
BEGIN;

INSERT INTO users (id, email, name, is_active, created_at)
VALUES 
    ('user-1', 'active@example.com', 'Active User', TRUE, '2024-01-01'),
    ('user-2', 'inactive@example.com', 'Inactive User', FALSE, '2024-01-01'),
    ('user-3', 'deleted@example.com', 'Deleted User', TRUE, '2024-01-01');

UPDATE users SET deleted_at = NOW() WHERE id = 'user-3';

-- Test query
SELECT COUNT(*) AS result
FROM users
WHERE is_active = TRUE
AND deleted_at IS NULL;
-- Expected: 1

ROLLBACK;
```

## Documentation

### Document Schema

```sql
-- ✅ Good: Document tables and columns
COMMENT ON TABLE users IS 
'User accounts in the system. Includes both active and soft-deleted users.';

COMMENT ON COLUMN users.email IS 
'User email address. Must be unique and is used for authentication.';

COMMENT ON COLUMN users.deleted_at IS 
'Timestamp when user was soft-deleted. NULL for active users.';
```

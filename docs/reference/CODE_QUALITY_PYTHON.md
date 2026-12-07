# Python Code Quality Guidelines

## Python Development Standards

These guidelines apply to Python projects, emphasizing type safety, functional patterns, and modern Python best practices.

## Type System

### Type Hints Everywhere

```python
# ✅ Good: Complete type hints
from typing import List, Dict, Optional, Union
from dataclasses import dataclass

def calculate_total(
    items: List[Dict[str, float]],
    tax_rate: float
) -> float:
    """Calculate total with tax applied."""
    subtotal = sum(item["price"] for item in items)
    return subtotal * (1 + tax_rate)

# ❌ Bad: No type hints
def calculate_total(items, tax_rate):
    subtotal = sum(item["price"] for item in items)
    return subtotal * (1 + tax_rate)
```

### Modern Type Hints (Python 3.10+)

```python
# ✅ Good: Modern type hints (Python 3.10+)
def process_users(
    users: list[dict[str, str | int]],
    filter_active: bool = True
) -> list[dict[str, str | int]]:
    """Process user data with optional filtering."""
    if filter_active:
        return [u for u in users if u.get("active")]
    return users

# ⚠️ Acceptable for Python 3.9 and below
from typing import List, Dict, Union

def process_users(
    users: List[Dict[str, Union[str, int]]],
    filter_active: bool = True
) -> List[Dict[str, Union[str, int]]]:
    """Process user data with optional filtering."""
    if filter_active:
        return [u for u in users if u.get("active")]
    return users
```

### Use dataclasses and Pydantic

```python
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

# ✅ Good: Dataclass for simple data structures
@dataclass
class User:
    id: str
    email: str
    name: str
    created_at: datetime

# ✅ Good: Pydantic for validation and API models
from pydantic import BaseModel, EmailStr, Field

class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=0, le=150)

class User(BaseModel):
    id: str
    email: EmailStr
    name: str
    created_at: datetime

    class Config:
        frozen = True  # Make immutable
```

### Type Checking with mypy

```python
# Run mypy for type checking
# mypy --strict your_module.py

# ✅ Good: Explicit Optional
def find_user(user_id: str) -> Optional[User]:
    """Return user if found, None otherwise."""
    # Implementation
    return None

# ❌ Bad: Implicit None
def find_user(user_id: str) -> User:
    """This can return None but type says User."""
    return None  # Type error!
```

## Functional Patterns

### Prefer Comprehensions and Functional Constructs

```python
# ✅ Good: List comprehension
active_users = [
    user for user in users 
    if user.is_active
]

# ✅ Good: Generator expression for large datasets
total = sum(
    item.price for item in items 
    if item.category == "electronics"
)

# ✅ Good: map/filter for transformations
from operator import attrgetter

user_emails = map(attrgetter('email'), users)
active_users = filter(lambda u: u.is_active, users)

# ❌ Avoid: Imperative loops for simple operations
active_users = []
for user in users:
    if user.is_active:
        active_users.append(user)
```

### Immutability

```python
from typing import NamedTuple
from dataclasses import dataclass, replace

# ✅ Good: Immutable with NamedTuple
class Point(NamedTuple):
    x: float
    y: float
    
    def move(self, dx: float, dy: float) -> 'Point':
        return Point(self.x + dx, self.y + dy)

# ✅ Good: Immutable with frozen dataclass
@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    
    def with_email(self, email: str) -> 'User':
        return replace(self, email=email)

# ✅ Good: Immutable updates with dicts (Python 3.9+)
original = {"name": "Alice", "age": 30}
updated = original | {"age": 31}  # Creates new dict

# ❌ Bad: Mutating in place
def update_user_email(user: User, email: str) -> None:
    user.email = email  # Mutation!
```

### Pure Functions

```python
from typing import Sequence

# ✅ Good: Pure function
def calculate_discount(price: Decimal, discount_percent: Decimal) -> Decimal:
    """Calculate discounted price."""
    return price * (1 - discount_percent / 100)

# ✅ Good: Pure function with immutable data
def apply_discounts(
    items: Sequence[dict[str, Decimal]], 
    discount: Decimal
) -> list[dict[str, Decimal]]:
    """Return new list with discounts applied."""
    return [
        {**item, "price": calculate_discount(item["price"], discount)}
        for item in items
    ]

# ❌ Bad: Side effects
global_discount = Decimal("0")

def calculate_discount(price: Decimal) -> Decimal:
    global global_discount
    global_discount += Decimal("10")  # Side effect!
    return price * (1 - global_discount / 100)
```

### Function Composition

```python
from functools import reduce, partial
from typing import Callable, TypeVar

T = TypeVar('T')

# ✅ Good: Function composition
def compose(*functions: Callable) -> Callable:
    """Compose functions right to left."""
    return reduce(lambda f, g: lambda x: f(g(x)), functions)

# Usage
def double(x: int) -> int:
    return x * 2

def add_one(x: int) -> int:
    return x + 1

def square(x: int) -> int:
    return x * x

transform = compose(square, add_one, double)
result = transform(5)  # square(add_one(double(5))) = square(11) = 121

# ✅ Good: Partial application
from operator import mul

double = partial(mul, 2)
triple = partial(mul, 3)

numbers = [1, 2, 3, 4, 5]
doubled = list(map(double, numbers))
```

## Error Handling

### Let It Fail (Development)

```python
# ✅ Good: Let it fail during development
def fetch_user_data(user_id: str) -> dict[str, any]:
    """Fetch user data from API."""
    response = requests.get(f"/api/users/{user_id}")
    response.raise_for_status()  # Raises on HTTP errors
    return response.json()

# ❌ Bad: Hiding errors during development
def fetch_user_data(user_id: str) -> dict[str, any] | None:
    """Fetch user data from API."""
    try:
        response = requests.get(f"/api/users/{user_id}")
        return response.json()
    except Exception as e:
        print(f"Error: {e}")
        return None  # Hides the error!
```

### When Error Handling Is Needed

```python
from typing import TypeVar, Callable
import time

T = TypeVar('T')

# ✅ Good: Retry logic for flaky operations
def retry(
    func: Callable[[], T],
    max_attempts: int = 3,
    delay: float = 1.0
) -> T:
    """Retry function with exponential backoff."""
    last_error: Exception | None = None
    
    for attempt in range(max_attempts):
        try:
            return func()
        except Exception as e:
            last_error = e
            if attempt < max_attempts - 1:
                time.sleep(delay * (attempt + 1))
    
    raise last_error  # type: ignore

# ✅ Good: Context manager for resource cleanup
from contextlib import contextmanager
from typing import Iterator

@contextmanager
def database_transaction(db: Database) -> Iterator[Transaction]:
    """Context manager for database transactions."""
    transaction = db.begin()
    try:
        yield transaction
        transaction.commit()
    except Exception:
        transaction.rollback()
        raise

# Usage
with database_transaction(db) as tx:
    tx.execute("INSERT INTO users ...")
```

### Result Type Pattern

```python
from typing import TypeVar, Generic, Union
from dataclasses import dataclass

T = TypeVar('T')
E = TypeVar('E')

@dataclass(frozen=True)
class Ok(Generic[T]):
    value: T

@dataclass(frozen=True)
class Err(Generic[E]):
    error: E

Result = Union[Ok[T], Err[E]]

# ✅ Good: Explicit error handling with Result type
def parse_int(value: str) -> Result[int, str]:
    """Parse string to int, returning Result."""
    try:
        return Ok(int(value))
    except ValueError as e:
        return Err(str(e))

# Usage
result = parse_int("42")
match result:
    case Ok(value):
        print(f"Parsed: {value}")
    case Err(error):
        print(f"Error: {error}")
```

## Code Organization

### Module Structure

```python
"""
User service for managing user accounts.

This module provides functions for creating, updating, and authenticating users.
"""

# 1. Standard library imports
from datetime import datetime
from typing import Optional
import hashlib

# 2. Third-party imports
from pydantic import BaseModel, EmailStr
import bcrypt

# 3. Local imports
from .database import Database
from .types import UserId, User

# 4. Constants
MAX_LOGIN_ATTEMPTS = 5
PASSWORD_MIN_LENGTH = 8

# 5. Types (if not in separate types module)
class UserCreate(BaseModel):
    email: EmailStr
    password: str

# 6. Helper functions (private)
def _hash_password(password: str) -> str:
    """Hash password using bcrypt."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def _verify_password(password: str, hashed: str) -> bool:
    """Verify password against hash."""
    return bcrypt.checkpw(password.encode(), hashed.encode())

# 7. Public functions
def create_user(db: Database, email: str, password: str) -> User:
    """Create a new user account."""
    # Implementation
    pass

def authenticate_user(
    db: Database, 
    email: str, 
    password: str
) -> Optional[User]:
    """Authenticate user with email and password."""
    # Implementation
    pass
```

### Package Structure

```
src/
├── __init__.py
├── main.py
├── config.py
├── database/
│   ├── __init__.py
│   ├── connection.py
│   └── migrations/
├── models/
│   ├── __init__.py
│   ├── user.py
│   └── order.py
├── services/
│   ├── __init__.py
│   ├── user_service.py
│   └── order_service.py
├── api/
│   ├── __init__.py
│   ├── routes.py
│   └── dependencies.py
└── utils/
    ├── __init__.py
    └── validators.py
```

## Naming Conventions

### Follow PEP 8

```python
# ✅ Good: PEP 8 naming conventions
class UserAccount:  # PascalCase for classes
    pass

def calculate_total_price(items: list[Item]) -> Decimal:  # snake_case for functions
    pass

MAX_RETRIES = 3  # UPPER_SNAKE_CASE for constants
user_count = 0   # snake_case for variables

# ❌ Bad: Inconsistent naming
class user_account:  # Should be PascalCase
    pass

def CalculateTotalPrice(items: list[Item]) -> Decimal:  # Should be snake_case
    pass

maxRetries = 3  # Should be UPPER_SNAKE_CASE
```

### Descriptive Names

```python
# ✅ Good: Descriptive names
def fetch_active_users_by_organization(org_id: str) -> list[User]:
    pass

# ❌ Bad: Abbreviated or unclear
def get_users(id: str) -> list[User]:
    pass
```

## Dependencies

### Use Modern Package Management

```bash
# Use uv for fast package management
uv pip install <package>
uv pip install --requirement requirements.txt

# Or use poetry for project management
poetry add <package>
poetry add --group dev <package>
```

### Requirements Files

```python
# requirements.txt - Production dependencies
fastapi==0.104.1
pydantic==2.5.0
sqlalchemy==2.0.23

# requirements-dev.txt - Development dependencies
-r requirements.txt
pytest==7.4.3
mypy==1.7.0
ruff==0.1.6
```

### Evaluate Before Adding

```python
"""
Dependency Evaluation: pydantic

Purpose: Data validation and settings management

Alternatives considered:
- dataclasses: No runtime validation
- attrs: Less ergonomic validation
- marshmallow: More verbose, older design

Trade-offs:
+ Excellent type inference
+ Built-in validation
+ JSON serialization
+ Active maintenance
- Bundle size: ~1MB installed

Recommendation: Add pydantic
"""
```

## Code Quality Tools

### Use Ruff for Linting and Formatting

```toml
# pyproject.toml
[tool.ruff]
line-length = 88
target-version = "py311"

[tool.ruff.lint]
select = [
    "E",   # pycodestyle errors
    "W",   # pycodestyle warnings
    "F",   # pyflakes
    "I",   # isort
    "B",   # flake8-bugbear
    "C4",  # flake8-comprehensions
    "UP",  # pyupgrade
]

[tool.mypy]
strict = true
warn_return_any = true
warn_unused_configs = true
```

```bash
# Format code
ruff format .

# Lint code
ruff check .

# Type check
mypy src/
```

## Common Patterns

### Context Managers

```python
# ✅ Good: Custom context manager
from contextlib import contextmanager
from typing import Iterator

@contextmanager
def timer(label: str) -> Iterator[None]:
    """Context manager for timing code blocks."""
    import time
    start = time.time()
    try:
        yield
    finally:
        elapsed = time.time() - start
        print(f"{label}: {elapsed:.2f}s")

# Usage
with timer("Data processing"):
    process_large_dataset()
```

### Descriptors

```python
# ✅ Good: Descriptor for validation
class ValidatedString:
    """Descriptor that validates string length."""
    
    def __init__(self, min_length: int, max_length: int):
        self.min_length = min_length
        self.max_length = max_length
        self.name = ""
    
    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name
    
    def __get__(self, obj: object, objtype: type = None) -> str:
        if obj is None:
            return self  # type: ignore
        return obj.__dict__.get(self.name, "")
    
    def __set__(self, obj: object, value: str) -> None:
        if not isinstance(value, str):
            raise TypeError(f"{self.name} must be a string")
        if not self.min_length <= len(value) <= self.max_length:
            raise ValueError(
                f"{self.name} must be between {self.min_length} "
                f"and {self.max_length} characters"
            )
        obj.__dict__[self.name] = value

class User:
    name = ValidatedString(1, 100)
    
    def __init__(self, name: str):
        self.name = name
```

### Protocols for Structural Typing

```python
from typing import Protocol

# ✅ Good: Protocol for structural typing
class Drawable(Protocol):
    """Anything that can be drawn."""
    
    def draw(self) -> None:
        """Draw the object."""
        ...

class Circle:
    def draw(self) -> None:
        print("Drawing circle")

class Square:
    def draw(self) -> None:
        print("Drawing square")

def render(obj: Drawable) -> None:
    """Render any drawable object."""
    obj.draw()

# Both Circle and Square satisfy Drawable protocol
render(Circle())
render(Square())
```

## Database Patterns

### Use SQL Files for Complex Queries

```python
# queries.py
from pathlib import Path

QUERIES_DIR = Path(__file__).parent / "sql"

def load_query(name: str) -> str:
    """Load SQL query from file."""
    query_path = QUERIES_DIR / f"{name}.sql"
    return query_path.read_text()

# Usage
GET_ACTIVE_USERS = load_query("get_active_users")
```

```sql
-- sql/get_active_users.sql
SELECT 
    u.id,
    u.email,
    u.name,
    u.created_at
FROM users u
WHERE 
    u.is_active = TRUE
    AND u.deleted_at IS NULL
    AND u.created_at > %(since)s
ORDER BY u.created_at DESC
LIMIT %(limit)s;
```

```python
# Usage with parameters
def get_active_users(
    db: Database, 
    since: datetime, 
    limit: int = 100
) -> list[User]:
    """Get active users since a specific date."""
    rows = db.execute(
        GET_ACTIVE_USERS,
        {"since": since, "limit": limit}
    )
    return [User(**row) for row in rows]
```

### Type-Safe Database Access

```python
from typing import TypedDict

# ✅ Good: Type-safe row representation
class UserRow(TypedDict):
    id: str
    email: str
    name: str
    created_at: datetime

def fetch_user(db: Database, user_id: str) -> User | None:
    """Fetch user by ID."""
    row: UserRow | None = db.execute_one(
        "SELECT id, email, name, created_at FROM users WHERE id = %(id)s",
        {"id": user_id}
    )
    
    if row is None:
        return None
    
    return User(**row)
```

## Testing Patterns

### Fixtures and Type Safety

```python
import pytest
from typing import Generator

# ✅ Good: Type-safe fixtures
@pytest.fixture
def database() -> Generator[Database, None, None]:
    """Provide test database."""
    db = Database(":memory:")
    db.migrate()
    yield db
    db.close()

@pytest.fixture
def sample_user() -> User:
    """Provide sample user for testing."""
    return User(
        id="test-id",
        email="test@example.com",
        name="Test User",
        created_at=datetime.now()
    )

def test_user_creation(database: Database) -> None:
    """Test creating a user."""
    user = create_user(database, "new@example.com", "password123")
    assert user.email == "new@example.com"
```

## Anti-Patterns

### Avoid These

```python
# ❌ Bad: Bare except
try:
    dangerous_operation()
except:  # Catches everything including KeyboardInterrupt!
    pass

# ✅ Good: Specific exceptions
try:
    dangerous_operation()
except ValueError as e:
    handle_value_error(e)

# ❌ Bad: Mutable default arguments
def add_item(item: str, items: list[str] = []) -> list[str]:
    items.append(item)
    return items

# ✅ Good: Immutable default
def add_item(item: str, items: list[str] | None = None) -> list[str]:
    if items is None:
        items = []
    return [*items, item]

# ❌ Bad: Using isinstance for type checking
def process(value: str | int) -> str:
    if isinstance(value, str):
        return value
    else:
        return str(value)

# ✅ Good: Pattern matching (Python 3.10+)
def process(value: str | int) -> str:
    match value:
        case str():
            return value
        case int():
            return str(value)
```

## Performance Considerations

### Only Optimize When Needed

```python
# ✅ Good: Clear code first
def get_user_emails(users: list[User]) -> list[str]:
    """Extract email addresses from users."""
    return [user.email for user in users]

# ⚠️ Only if profiling shows bottleneck:
def get_user_emails_optimized(users: list[User]) -> list[str]:
    """
    Optimized email extraction for large user lists (10k+).
    
    Profiling showed 200ms for list comprehension with 100k users.
    This reduces to 50ms using operator.attrgetter.
    
    See: performance-analysis.md for benchmarks
    """
    from operator import attrgetter
    return list(map(attrgetter('email'), users))
```

### Use Generators for Large Datasets

```python
# ✅ Good: Generator for memory efficiency
def process_large_file(filepath: Path) -> Generator[dict, None, None]:
    """Process large file line by line."""
    with filepath.open() as f:
        for line in f:
            yield parse_line(line)

# Usage
for record in process_large_file(Path("large_data.jsonl")):
    process_record(record)
```

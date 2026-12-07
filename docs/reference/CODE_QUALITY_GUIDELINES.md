# Code Quality Guidelines

## Philosophy

Write code that is simple, explicit, and maintainable. Prioritize clarity over cleverness. Let the application fail fast during development so bugs can be identified and fixed at their source.

## Universal Principles

### Type Safety & Clarity
- **Type Annotations**: Use strong typing in all languages that support it. Every function parameter and return value should have explicit type annotations.
- **Self-Documenting Code**: Code should be clear enough that the "what" is obvious. Comments should explain "why" (intent and business logic), not "how" (implementation details).

### Abstraction & Code Organization

#### When to Abstract
Only create abstractions when they provide meaningful value. Evaluate each abstraction by:

1. **Thickness**: Avoid thin wrappers that merely call another function. An abstraction should add meaningful logic, type safety, or simplification.
2. **Duplication**: Don't abstract on the second occurrence. Wait until you see the pattern 3+ times before creating an abstraction.
3. **Indirection Cost**: Every abstraction adds cognitive load. The benefit must outweigh the cost of following the indirection.

**Exception**: If duplication is likely to cause bugs that significantly impact functionality, refactor more aggressively.

#### File Structure & Separation of Concerns
- **Language Separation**: Keep languages in their appropriate files:
  - Python code in `.py` files
  - TypeScript/JavaScript in `.ts`/`.js` files
  - CSS in `.css` files
  - SQL in `.sql` files or constants with proper formatting
  - Bash in `.sh` files or `justfile` commands
- **No Embedding**: Never embed large blocks of CSS, JavaScript, or SQL as inline strings in other languages. Import or reference them instead.
- **SQL Queries**: Complex SQL queries should be in constants or separate files with:
  - Clean formatting
  - Proper indentation
  - Parameter placeholders clearly marked
  - Comments explaining complex joins or logic
- **Scripts**: Scripts should be in the scripts directory and organized into the logical directories and subdirectories. See examples described in the scripts README.md file.

#### Function Size
- Functions can be longer if they represent a single, cohesive task
- Prioritize clarity over arbitrary line limits
- If a function does one thing well and is readable, length is acceptable
- Split functions when they do multiple distinct things, not based on line count

### Error Handling

**No Defensive Error Handling During Development**

- Do not add try/catch blocks or error handling during initial feature development
- Let the application fail with full stack traces so bugs can be identified quickly
- Error handling should only be added surgically in specific cases where graceful degradation is truly needed
- Most errors should crash the app so they can be fixed permanently

**When Error Handling Is Appropriate:**
- External API calls that may timeout
- File I/O where files may not exist
- User input validation
- Network operations
- Database connection failures where retry logic is needed

### Code Style

#### Explicitness vs. Conciseness
- **Favor Explicit**: Write explicit, readable code over overly concise code
- **Avoid Magic**: Don't rely heavily on language tricks, implicit behavior, or "clever" solutions
- **Convention Over Confusion**: Use idiomatic patterns for your language, but prefer explicit over implicit when there's ambiguity

#### Readability First
- Prioritize readability over performance optimizations unless performance is explicitly a concern
- Write code for humans first, machines second
- Optimize only when profiling shows a bottleneck

#### Comments
- Explain **why** (intent, business logic, non-obvious decisions)
- Don't explain **how** (implementation should be self-evident)
- Document assumptions and constraints
- Link to relevant decision records or documentation

### Implementation Standards

#### No Mocks or Placeholders
- Never create mock implementations or placeholder code as examples
- If you cannot implement something properly, stop and ask what information or resources are needed
- All code should be production-ready and realistic
- Use feature flags or conditional logic if you need to stub temporarily

#### Dependencies
- **Prefer Libraries**: Use well-maintained third-party libraries over writing complex functionality from scratch
- **Decision Process**: Before adding a dependency, provide:
  - Why we need it
  - Is it only a thin abstraction over a couple of methods
  - Alternatives considered
  - Trade-offs (bundle size, maintenance, security)
  - Recommendation with reasoning
- **Evaluation Criteria**:
  - Is it actively maintained?
  - What's the bundle size/overhead?
  - Does it have good documentation?
  - What are the licensing implications?

#### Design Patterns
- Use the simplest solution that works
- Apply formal design patterns only when they meaningfully simplify the code
- Don't use patterns for the sake of patterns
- Prefer composition over inheritance
- Value readability over adherence to any specific pattern
- Prefer event-driven over tight-coupling
- Write to a queue for resilience (pub-sub pattern) to avoid shared database pattern
- Read from the database
- Always support observability of context - logs, traces, metrics
- Always support test-driven development 
- Where feasible support acceptance test driven development (ATDD) or behaviour-driven development (BDD) patterns
- Prefer test specs in Gherkin with data tables to driven more coverage and decouple implementation detail from consistent customer functionality

#### Programming Paradigm
- **Functional Preferred**: Favor functional programming patterns where appropriate
  - Pure functions (no side effects)
  - Immutability for data transformations
  - Function composition
  - Declarative over imperative
- **Stateful When Needed**: Use databases (SQLite, PostgreSQL) for state management
- **OOP Sparingly**: Object-oriented patterns acceptable when:
  - Managing complex state that doesn't fit a database
  - Modeling entities with behavior
  - There's a strong reason that outweighs functional alternatives

#### Data Structures
- **Immutable by Default**: Prefer immutable data structures for data transformations
- **Mutable When Building**: Mutable state is acceptable when:
  - Building up complex objects
  - Managing application state
  - Performance requires it (with documentation)
- **Be Explicit**: Make mutability vs. immutability clear in your code

## Language-Specific Guidelines

See language-specific guides for details:
- [Python Guidelines](./CODE_QUALITY_PYTHON.md)
- [SQL Guidelines](./CODE_QUALITY_SQL.md)
- [Bash Guidelines](./CODE_QUALITY_BASH.md)

## Verification & Documentation

### Always Verify
- Check framework/library documentation (use Context7, DeepWiki, or official docs)
- Test that features work after implementation
- For web applications, use Playwright for verification
- Check `justfile` for serving and testing commands

### Living Documentation
- Keep documentation up to date as code changes
- Document assumptions in ADRs (Architecture Decision Records) - see docs/reference/DECISIONS_SPEC.md for the guidelines and format.
- Follow the versioning scheme in `docs/vNEXT` (default) or `docs/vX-X` (specific version)
- Follow `docs/vX-X/BRIEF.md` to steer the plan and the work.
- Update `docs/vX-X/PLAN.md` to structure the work.
- Update `docs/vX-X/todos.md` to specify details and track the work.
- Reference relevant decision records in code comments when appropriate
- Proactively propose decisions as draft ADRs/decisions in `docs/decisions` directory and expect feedback and revisions. Note decisions are immutable and can only be replaced by new decisions once implemented. Always start with a draft and expect feedback and revisions. See docs/reference/DECISIONS_SPEC.md for the guidelines and format.

## Test-Driven Development (TDD, BDD, ATDD)

### When to Use Each Approach

**Test-Driven Development (TDD)** - Unit/Integration level
- Writing tests before implementation code
- Use when building new functions, modules, or components with clear contracts
- Red → Green → Refactor cycle
- Focus on technical correctness and edge cases
- Component integration tests should be written to test the component in isolation and may use mock dependencies (e.g. using Bun.spyOn) to simulate external dependencies. 

**Behavior-Driven Development (BDD)** - Feature level  
- Describing behavior in plain language (Given/When/Then)
- Use when implementing user-facing features or business logic
- Bridges communication between technical and non-technical stakeholders
- Focus on business value and user outcomes

**Acceptance Test-Driven Development (ATDD)** - System level
- Defining acceptance criteria before development
- Use when building complete features or user stories
- Validates that the system meets business requirements
- Focus on end-to-end user workflows

### TDD Workflow

```
1. Write a failing test that defines desired behavior
2. Run the test (it should fail - RED)
3. Write minimal code to make the test pass
4. Run the test (it should pass - GREEN)
5. Refactor code while keeping tests green
6. Repeat
```

**Example TDD Cycle:**
```typescript
// 1. Write failing test
test('calculateDiscount returns correct discounted price', () => {
  expect(calculateDiscount(100, 10)).toBe(90);
});

// 2. Run test → FAILS (function doesn't exist)

// 3. Write minimal implementation
function calculateDiscount(price: number, percent: number): number {
  return price - (price * percent / 100);
}

// 4. Run test → PASSES

// 5. Refactor if needed (e.g., add validation)
function calculateDiscount(price: number, percent: number): number {
  if (percent < 0 || percent > 100) {
    throw new Error('Invalid discount percentage');
  }
  return price - (price * percent / 100);
}

// 6. Add more tests for edge cases, repeat
```

### BDD Workflow

```
1. Write scenarios in Given/When/Then format
2. Implement step definitions
3. Run scenarios (should fail)
4. Implement feature code
5. Run scenarios (should pass)
6. Refactor
```

**Example BDD Scenario:**
```gherkin
Feature: User Authentication
  As a user
  I want to log in with my credentials
  So that I can access my account

  Scenario: Successful login with valid credentials
    Given I am on the login page
    And I have a registered account with email "user@example.com"
    When I enter email "user@example.com"
    And I enter password "correct_password"
    And I click the "Login" button
    Then I should be redirected to the dashboard
    And I should see a welcome message "Welcome back!"

  Scenario: Failed login with invalid password
    Given I am on the login page
    And I have a registered account with email "user@example.com"
    When I enter email "user@example.com"
    And I enter password "wrong_password"
    And I click the "Login" button
    Then I should see an error message "Invalid credentials"
    And I should remain on the login page
```

### ATDD Workflow

```
1. Define acceptance criteria with stakeholders
2. Write acceptance tests based on criteria
3. Run tests (should fail)
4. Implement feature incrementally
5. Run tests continuously
6. When all acceptance tests pass, feature is complete
```

**Example Acceptance Criteria:**
```markdown
## User Story: Process Order

As a customer
I want to complete my purchase
So that I receive my items

### Acceptance Criteria

1. User can add items to cart
   - Given I am viewing a product
   - When I click "Add to Cart"
   - Then the item appears in my cart
   - And the cart count increases by 1

2. User can checkout with payment
   - Given I have items in my cart
   - When I proceed to checkout
   - And I enter valid payment information
   - Then my order is created
   - And I receive an order confirmation email
   - And my cart is emptied

3. Inventory is updated after purchase
   - Given a product has 10 items in stock
   - When a customer purchases 2 items
   - Then the product stock should be 8
   - And the stock should not go below 0
```

### Guidelines for Test-First Development

#### Do Write Tests First When:
- Building new features from scratch
- Implementing well-defined business logic
- Fixing bugs (write test that reproduces bug, then fix)
- Refactoring existing code (tests ensure no regression)
- Working on critical path functionality
- API contracts are clear and stable

#### Start with Implementation When:
- Rapidly prototyping to explore solutions
- API contracts are still being discovered
- Integrating with unfamiliar third-party systems (explore first, then test)
- Building throw-away spike code
- Working with unstable requirements

**Note:** Even when not writing tests first, add tests before considering the feature complete.

### Test Pyramid

Follow the test pyramid for balanced test coverage:

```
        /\
       /  \        E2E/Acceptance Tests (Few)
      /____\       - Slow, expensive, brittle
     /      \      - Test complete user workflows
    /        \     - Use Playwright, Cypress
   /__________\    
  /            \   Integration Tests (Some)
 /              \  - Test component interactions
/________________\ - Test with real databases, APIs
                   
__________________  Unit Tests (Many)
                    - Fast, cheap, stable
                    - Test individual functions
                    - Test business logic
```

### Test Organization

**By Feature (Recommended):**
```
src/
├── features/
│   ├── auth/
│   │   ├── auth.service.ts
│   │   ├── auth.service.spec.ts      # Unit tests
│   │   ├── auth.integration.spec.ts   # Integration tests
│   │   └── auth.e2e.spec.ts          # E2E tests
│   └── orders/
│       ├── order.service.ts
│       └── order.service.spec.ts
tests/
├── acceptance/                         # ATDD tests
│   └── checkout.feature
└── support/
    └── steps/
```

**By Test Type (Alternative):**
```
src/
└── features/
    ├── auth/
    └── orders/
tests/
├── unit/
├── integration/
├── e2e/
└── acceptance/
```

### Test Naming Conventions

**Unit Tests:**
```typescript
// ✅ Good: Descriptive test names
describe('calculateDiscount', () => {
  it('returns original price when discount is 0', () => {});
  it('applies percentage discount correctly', () => {});
  it('throws error when discount is negative', () => {});
  it('throws error when discount exceeds 100', () => {});
});

// ❌ Bad: Vague test names
describe('calculateDiscount', () => {
  it('works', () => {});
  it('test 1', () => {});
});
```

**BDD Tests:**
```gherkin
# ✅ Good: User-focused scenarios
Scenario: Customer completes purchase with valid payment
Scenario: Payment fails due to insufficient funds
Scenario: Guest checkout without creating account

# ❌ Bad: Technical implementation details
Scenario: POST request to /api/orders returns 201
Scenario: Database transaction commits successfully
```

### Integration with CI/CD

```yaml
# Example: Run different test types at different stages

# On every commit (fast feedback)
- Run unit tests
- Run linting

# On pull request (thorough validation)
- Run unit tests
- Run integration tests
- Run acceptance tests for affected features

# Before deployment (comprehensive check)
- Run all unit tests
- Run all integration tests
- Run all E2E tests
- Run smoke tests
```

### Test Data Management

**For Unit Tests:**
- Use factories or builders for test data
- Keep test data minimal and relevant
- Make test data explicit in the test

```typescript
// ✅ Good: Factory pattern for test data
function createTestUser(overrides?: Partial<User>): User {
  return {
    id: 'test-123',
    email: 'test@example.com',
    name: 'Test User',
    isActive: true,
    ...overrides
  };
}

test('deactivate user', () => {
  const user = createTestUser({ isActive: true });
  const result = deactivateUser(user);
  expect(result.isActive).toBe(false);
});
```

**For Integration/E2E Tests:**
- Use database transactions that rollback after each test
- Seed data before test suite
- Clean up test data after tests
- Use separate test database

### Mocking Strategy

During development (as per "let it fail" philosophy):
- **Minimize mocking** - Let real failures surface
- **Mock external dependencies only** - APIs, payment gateways, email services
- **Don't mock internal modules** - Integration tests catch real issues

```typescript
// ✅ Good: Mock external API
test('fetchUserData handles API failure', async () => {
  const mockFetch = jest.fn().mockRejectedValue(new Error('API down'));
  const result = await fetchUserData(mockFetch, 'user-123');
  // Test error handling
});

// ❌ Bad: Mocking everything (defeats purpose of integration test)
test('processOrder', async () => {
  const mockDB = jest.fn();
  const mockPayment = jest.fn();
  const mockEmail = jest.fn();
  const mockInventory = jest.fn();
  // Too much mocking - not testing real integration
});
```

### Coverage Goals

- **Unit Tests:** Aim for 80%+ coverage of business logic
- **Integration Tests:** Cover critical paths and component interactions
- **E2E Tests:** Cover primary user workflows and happy paths
- **Acceptance Tests:** Cover all defined acceptance criteria

**Remember:** 100% coverage doesn't mean bug-free. Focus on testing behavior, not implementation details.

### Documentation in Tests

Tests serve as living documentation:

```typescript
// ✅ Good: Tests document behavior
describe('Order Discount System', () => {
  describe('when user is a premium member', () => {
    it('applies 20% discount to all orders', () => {});
    it('stacks with promotional codes up to 50% total', () => {});
    it('does not apply to sale items', () => {});
  });
  
  describe('when user is a regular member', () => {
    it('applies 10% discount to orders over $100', () => {});
    it('does not discount orders under $100', () => {});
  });
});
```

### When Tests Become a Burden

If tests feel like they're slowing you down:

1. **Too brittle?** → Test behavior, not implementation
2. **Too slow?** → Parallelize or optimize test setup
3. **Too many false positives?** → Improve test isolation
4. **Hard to understand?** → Refactor tests for clarity
5. **Mocking everything?** → Reduce mocking, use real dependencies more

**Solution:** Treat test code with the same quality standards as production code.

## Decision Framework

When in doubt about code quality decisions:

1. **Check Documentation**: Look for ADRs, BRIEF.md, PLAN.md in versioned directories
2. **Follow Existing Patterns**: Maintain consistency with the codebase
3. **Ask First**: If uncertain, stop and ask rather than guessing
4. **Simple First**: Start with the simplest solution, refactor if needed
5. **Test Assumptions**: Verify approaches with documentation and testing

## Anti-Patterns to Avoid

- ❌ Thin wrapper abstractions that add no value
- ❌ Premature optimization without profiling
- ❌ Defensive error handling that hides bugs
- ❌ Magic numbers or strings without constants
- ❌ Mixing languages in inappropriate places (CSS in Python, large SQL queries in inline strings)
- ❌ Over-engineering with unnecessary patterns
- ❌ Mock implementations in production code
- ❌ Abstracting before seeing duplication 2+ times
- ❌ Adding dependencies without evaluation
- ❌ Clever code that sacrifices readability

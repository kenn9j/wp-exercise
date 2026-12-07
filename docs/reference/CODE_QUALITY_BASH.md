# Bash & Justfile Code Quality Guidelines

## Bash and Shell Scripting Standards

These guidelines apply to Bash scripts and `justfile` recipes, emphasizing safety, clarity, and maintainability.

## General Bash Principles

### Use Strict Mode

```bash
#!/usr/bin/env bash

# ✅ Good: Enable strict mode at the top of every script
set -euo pipefail
IFS=$'\n\t'

# -e: Exit on error
# -u: Exit on undefined variable
# -o pipefail: Exit if any command in a pipeline fails
# IFS: Set Internal Field Separator to prevent word splitting issues
```

### Shebang and Portability

```bash
# ✅ Good: Use env for portability
#!/usr/bin/env bash

# ❌ Bad: Hard-coded path
#!/bin/bash  # May not work on all systems
```

## Variables

### Quote Variables

```bash
# ✅ Good: Always quote variables
file_name="my file.txt"
cat "$file_name"

# Also quote in conditions
if [[ -f "$file_name" ]]; then
    echo "File exists"
fi

# ❌ Bad: Unquoted (breaks with spaces)
cat $file_name  # Fails if file_name contains spaces
```

### Use ${} for Clarity

```bash
# ✅ Good: Use braces for clarity
name="John"
echo "Hello, ${name}!"
echo "File: ${name}_backup.txt"

# ⚠️ Less clear
echo "Hello, $name!"
echo "File: $name_backup.txt"  # Tries to use $name_backup variable
```

### Uppercase for Environment Variables

```bash
# ✅ Good: Naming conventions
DATABASE_URL="postgres://localhost/db"  # Environment variable (uppercase)
local_var="value"                       # Local variable (lowercase)
readonly CONFIG_FILE="/etc/app.conf"   # Constant (uppercase)

# ❌ Bad: Inconsistent naming
database_url="postgres://localhost/db"  # Looks like local but is env
Local_Var="value"                       # Inconsistent case
```

### Declare Local Variables

```bash
# ✅ Good: Declare local variables in functions
function process_data() {
    local input_file="$1"
    local output_file="$2"
    local line_count
    
    line_count=$(wc -l < "$input_file")
    echo "Processing $line_count lines"
}

# ❌ Bad: Global variables in functions
function process_data() {
    input_file="$1"  # Pollutes global scope
    output_file="$2"
}
```

## Functions

### Function Definition

```bash
# ✅ Good: Clear function definition
function backup_database() {
    local db_name="$1"
    local backup_dir="$2"
    local timestamp
    
    timestamp=$(date +%Y%m%d_%H%M%S)
    
    echo "Backing up ${db_name}..."
    pg_dump "$db_name" > "${backup_dir}/${db_name}_${timestamp}.sql"
}

# ✅ Also acceptable: POSIX style
backup_database() {
    # Same content
}
```

### Function Documentation

```bash
# ✅ Good: Document functions
# Backup a PostgreSQL database
# Arguments:
#   $1 - Database name
#   $2 - Backup directory path
# Returns:
#   0 on success, 1 on failure
function backup_database() {
    local db_name="$1"
    local backup_dir="$2"
    
    if [[ ! -d "$backup_dir" ]]; then
        echo "Error: Backup directory does not exist" >&2
        return 1
    fi
    
    # Implementation
}
```

### Return Values

```bash
# ✅ Good: Use return codes
function check_file_exists() {
    local file_path="$1"
    
    if [[ -f "$file_path" ]]; then
        return 0
    else
        return 1
    fi
}

# Usage
if check_file_exists "data.txt"; then
    echo "File exists"
else
    echo "File not found"
fi

# ✅ Good: Echo output, return status
function get_file_size() {
    local file_path="$1"
    
    if [[ ! -f "$file_path" ]]; then
        echo "Error: File not found" >&2
        return 1
    fi
    
    stat -f%z "$file_path"  # Echo the result
    return 0
}

# Usage
if file_size=$(get_file_size "data.txt"); then
    echo "File size: $file_size bytes"
fi
```

## Error Handling

### Check Command Success

```bash
# ✅ Good: Check command exit status
if ! command -v docker &> /dev/null; then
    echo "Error: docker is not installed" >&2
    exit 1
fi

# ✅ Good: Use || for error handling
mkdir -p /tmp/backup || {
    echo "Error: Failed to create backup directory" >&2
    exit 1
}

# ✅ Good: Check specific commands even with set -e
set +e  # Temporarily disable exit on error
some_command_that_might_fail
exit_code=$?
set -e  # Re-enable exit on error

if [[ $exit_code -ne 0 ]]; then
    echo "Command failed with exit code: $exit_code" >&2
    exit 1
fi
```

### Trap for Cleanup

```bash
# ✅ Good: Use trap for cleanup
function cleanup() {
    local exit_code=$?
    
    echo "Cleaning up..."
    rm -f /tmp/temp_file_*
    
    exit $exit_code
}

trap cleanup EXIT ERR

# Script continues...
echo "Processing data..."
# Cleanup will run on exit or error
```

## Conditionals

### Use [[ ]] Instead of [ ]

```bash
# ✅ Good: Use [[ ]] (bash extended test)
if [[ -f "$file" && -r "$file" ]]; then
    echo "File exists and is readable"
fi

# String comparison
if [[ "$status" == "active" ]]; then
    echo "Status is active"
fi

# Pattern matching
if [[ "$filename" == *.txt ]]; then
    echo "Text file"
fi

# ❌ Avoid: [ ] (POSIX, less powerful)
if [ -f "$file" ] && [ -r "$file" ]; then
    echo "File exists and is readable"
fi
```

### Readable Conditionals

```bash
# ✅ Good: Readable multi-line conditionals
if [[ -f "$config_file" ]] &&
   [[ -r "$config_file" ]] &&
   [[ -s "$config_file" ]]; then
    echo "Config file is valid"
fi

# ✅ Good: Use case for multiple conditions
case "$environment" in
    production)
        echo "Production environment"
        ;;
    staging)
        echo "Staging environment"
        ;;
    development)
        echo "Development environment"
        ;;
    *)
        echo "Unknown environment: $environment" >&2
        exit 1
        ;;
esac
```

## Loops

### Arrays and Loops

```bash
# ✅ Good: Proper array usage
files=(
    "file1.txt"
    "file2.txt"
    "file3.txt"
)

for file in "${files[@]}"; do
    echo "Processing: $file"
    process_file "$file"
done

# ✅ Good: Loop over command output
while IFS= read -r line; do
    echo "Line: $line"
done < input.txt

# ✅ Good: Loop with find (handles spaces in filenames)
while IFS= read -r -d '' file; do
    echo "Found: $file"
done < <(find . -type f -name "*.log" -print0)
```

### Avoid Word Splitting

```bash
# ✅ Good: Use array for command arguments
args=(
    --verbose
    --output "file name with spaces.txt"
    --format json
)

my_command "${args[@]}"

# ❌ Bad: String with spaces
args="--verbose --output 'file name with spaces.txt' --format json"
my_command $args  # Word splitting breaks this
```

## Input and Output

### Read User Input

```bash
# ✅ Good: Read user input safely
read -r -p "Enter your name: " user_name

if [[ -z "$user_name" ]]; then
    echo "Error: Name cannot be empty" >&2
    exit 1
fi

echo "Hello, $user_name!"

# ✅ Good: Read with timeout
if read -r -t 10 -p "Continue? (y/n): " response; then
    if [[ "$response" == "y" ]]; then
        echo "Continuing..."
    fi
else
    echo "Timeout - no response"
fi
```

### Output Handling

```bash
# ✅ Good: Separate stdout and stderr
echo "Success message"                    # stdout
echo "Error message" >&2                 # stderr
echo "Warning message" >&2               # stderr

# ✅ Good: Redirect both to file
command > output.log 2>&1

# ✅ Good: Suppress output when needed
if command &>/dev/null; then
    echo "Command succeeded silently"
fi
```

### Logging

```bash
# ✅ Good: Simple logging function
function log() {
    local level="$1"
    shift
    local message="$*"
    local timestamp
    
    timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[${timestamp}] [${level}] ${message}"
}

function log_info() {
    log "INFO" "$@"
}

function log_error() {
    log "ERROR" "$@" >&2
}

# Usage
log_info "Starting process"
log_error "Failed to connect to database"
```

## Justfile Recipes

### Basic Recipe Structure

```make
# justfile

# Show available recipes
default:
    @just --list

# Install dependencies
install:
    npm install
    pip install -r requirements.txt

# Start development server
dev:
    @echo "Starting development server..."
    npm run dev

# Run tests
test:
    @echo "Running tests..."
    npm test
    pytest tests/

# Build for production
build:
    @echo "Building for production..."
    npm run build
```

### Recipe with Parameters

```make
# Deploy to environment
deploy environment:
    @echo "Deploying to {{ environment }}..."
    @if [ "{{ environment }}" = "production" ]; then \
        echo "Warning: Deploying to production!"; \
        read -p "Continue? (y/n) " -n 1 -r; \
        echo; \
        if [[ ! $$REPLY =~ ^[Yy]$$ ]]; then \
            echo "Deployment cancelled"; \
            exit 1; \
        fi; \
    fi
    ./scripts/deploy.sh {{ environment }}

# Database backup with default parameter
db-backup name='backup':
    @echo "Creating database backup: {{ name }}"
    pg_dump mydb > "backups/{{ name }}_$(date +%Y%m%d_%H%M%S).sql"
```

### Recipe Dependencies

```make
# Build dependencies
build: install lint
    @echo "Building application..."
    npm run build

# Run linter before building
lint:
    @echo "Running linter..."
    eslint src/
    ruff check .

# Install must run first
install:
    @echo "Installing dependencies..."
    npm install
    pip install -r requirements.txt
```

### Multi-line Commands

```make
# Setup development environment
setup:
    #!/usr/bin/env bash
    set -euo pipefail
    
    echo "Setting up development environment..."
    
    # Check prerequisites
    if ! command -v node &> /dev/null; then
        echo "Error: Node.js is not installed" >&2
        exit 1
    fi
    
    # Install dependencies
    npm install
    pip install -r requirements.txt
    
    # Setup database
    createdb myapp_dev || true
    psql myapp_dev < schema.sql
    
    echo "Setup complete!"

# Complex database migration
db-migrate:
    #!/usr/bin/env bash
    set -euo pipefail
    
    MIGRATIONS_DIR="migrations"
    DB_NAME="myapp_dev"
    
    for migration in "${MIGRATIONS_DIR}"/*.sql; do
        echo "Applying: $(basename "$migration")"
        psql "$DB_NAME" < "$migration"
    done
```

### Environment Variables

```make
# Set environment variables for recipes
export DATABASE_URL := "postgres://localhost/mydb"
export NODE_ENV := "development"

# Recipe using environment variables
seed-db:
    @echo "Seeding database: $DATABASE_URL"
    node scripts/seed.js

# Override environment variables
prod-deploy:
    @export NODE_ENV=production && \
    export DATABASE_URL=postgres://prod-host/mydb && \
    just build && \
    just deploy production
```

### Private Recipes

```make
# Private recipe (not shown in --list)
_private-helper:
    @echo "This is a private helper recipe"

# Public recipe using private helper
public-task: _private-helper
    @echo "This is a public task"
```

### Conditional Recipes

```make
# Conditional execution
deploy-staging:
    @if [ ! -f ".env.staging" ]; then \
        echo "Error: .env.staging not found" >&2; \
        exit 1; \
    fi
    @echo "Deploying to staging..."
    ./scripts/deploy.sh staging

# Check environment
check-env:
    @if [ -z "${DATABASE_URL:-}" ]; then \
        echo "Error: DATABASE_URL not set" >&2; \
        exit 1; \
    fi
    @echo "Environment check passed"
```

## Common Patterns

### Script Template

```bash
#!/usr/bin/env bash

#
# Script: backup.sh
# Description: Backup database and files
# Usage: ./backup.sh [options]
#

set -euo pipefail
IFS=$'\n\t'

# Constants
readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly BACKUP_DIR="/var/backups"
readonly LOG_FILE="/var/log/backup.log"

# Functions
function log_info() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] [INFO] $*" | tee -a "$LOG_FILE"
}

function log_error() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] [ERROR] $*" | tee -a "$LOG_FILE" >&2
}

function usage() {
    cat << EOF
Usage: $(basename "$0") [OPTIONS]

Options:
    -d, --database NAME    Database name to backup
    -o, --output DIR       Output directory (default: $BACKUP_DIR)
    -h, --help            Show this help message

Examples:
    $(basename "$0") --database mydb
    $(basename "$0") -d mydb -o /tmp/backups

EOF
    exit 1
}

function cleanup() {
    local exit_code=$?
    log_info "Cleaning up..."
    # Cleanup code here
    exit "$exit_code"
}

# Main
function main() {
    local database=""
    local output_dir="$BACKUP_DIR"
    
    # Parse arguments
    while [[ $# -gt 0 ]]; do
        case "$1" in
            -d|--database)
                database="$2"
                shift 2
                ;;
            -o|--output)
                output_dir="$2"
                shift 2
                ;;
            -h|--help)
                usage
                ;;
            *)
                echo "Unknown option: $1" >&2
                usage
                ;;
        esac
    done
    
    # Validate arguments
    if [[ -z "$database" ]]; then
        echo "Error: Database name is required" >&2
        usage
    fi
    
    # Setup
    trap cleanup EXIT ERR
    mkdir -p "$output_dir"
    
    # Execute backup
    log_info "Starting backup of $database"
    # Backup logic here
    log_info "Backup completed successfully"
}

# Run main function
main "$@"
```

### Checking Prerequisites

```bash
# ✅ Good: Check for required commands
function check_prerequisites() {
    local required_commands=(
        docker
        docker-compose
        node
        npm
    )
    
    local missing=()
    
    for cmd in "${required_commands[@]}"; do
        if ! command -v "$cmd" &> /dev/null; then
            missing+=("$cmd")
        fi
    done
    
    if [[ ${#missing[@]} -gt 0 ]]; then
        echo "Error: Missing required commands:" >&2
        printf '  - %s\n' "${missing[@]}" >&2
        exit 1
    fi
}

check_prerequisites
```

### Working with JSON

```bash
# ✅ Good: Use jq for JSON processing
function get_config_value() {
    local key="$1"
    local config_file="config.json"
    
    if [[ ! -f "$config_file" ]]; then
        echo "Error: Config file not found" >&2
        return 1
    fi
    
    jq -r ".$key" "$config_file"
}

# Usage
database_url=$(get_config_value "database.url")
echo "Database URL: $database_url"
```

## Anti-Patterns

### Avoid These

```bash
# ❌ Bad: Unquoted variables
file=$1
cat $file  # Breaks with spaces

# ✅ Good: Quoted variables
file="$1"
cat "$file"

# ❌ Bad: Using backticks
result=`command arg`

# ✅ Good: Use $()
result=$(command arg)

# ❌ Bad: ls parsing
for file in $(ls *.txt); do
    echo "$file"
done

# ✅ Good: Glob expansion
for file in *.txt; do
    echo "$file"
done

# ❌ Bad: [ ] instead of [[ ]]
if [ $var == "value" ]; then  # Breaks if var is empty

# ✅ Good: [[ ]] with quotes
if [[ "$var" == "value" ]]; then

# ❌ Bad: echo for complex output
echo "Line 1\nLine 2"  # Doesn't work as expected

# ✅ Good: Use printf or cat
printf "Line 1\nLine 2\n"

cat << EOF
Line 1
Line 2
EOF

# ❌ Bad: eval (security risk)
eval "$user_input"

# ✅ Good: Use proper command substitution and validation
if [[ "$user_input" =~ ^[a-zA-Z0-9_]+$ ]]; then
    "$user_input"
fi
```

## Testing Bash Scripts

### BATS (Bash Automated Testing System)

```bash
# test/backup.bats

#!/usr/bin/env bats

setup() {
    # Setup test environment
    export TEST_DIR="$(mktemp -d)"
    export BACKUP_DIR="$TEST_DIR/backups"
}

teardown() {
    # Cleanup
    rm -rf "$TEST_DIR"
}

@test "backup creates output directory" {
    run ./backup.sh --database test --output "$BACKUP_DIR"
    
    [ "$status" -eq 0 ]
    [ -d "$BACKUP_DIR" ]
}

@test "backup fails with missing database" {
    run ./backup.sh --output "$BACKUP_DIR"
    
    [ "$status" -eq 1 ]
    [[ "$output" =~ "Error: Database name is required" ]]
}
```

## Documentation

### Script Headers

```bash
#!/usr/bin/env bash

#
# Script: deploy.sh
# Description: Deploy application to specified environment
# Author: Your Name
# Date: 2024-01-01
# Version: 1.0.0
#
# Usage:
#   ./deploy.sh [environment]
#
# Arguments:
#   environment - Target environment (staging|production)
#
# Environment Variables:
#   DEPLOY_TOKEN - Authentication token for deployment
#   SLACK_WEBHOOK - Webhook URL for notifications (optional)
#
# Exit Codes:
#   0 - Success
#   1 - Invalid environment
#   2 - Missing required environment variables
#   3 - Deployment failed
#
# Examples:
#   ./deploy.sh staging
#   DEPLOY_TOKEN=abc123 ./deploy.sh production
#

set -euo pipefail
```

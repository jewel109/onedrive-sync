#!/bin/bash

# Flexible Rclone OneDrive Sync Script for Termux
# Usage: ./sync_onedrive.sh [local_path] [remote_path] [options]

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default configuration
DEFAULT_REMOTE_NAME="ru-72"  # Change this to your rclone remote name
DEFAULT_LOCAL_PATH="$HOME/storage/shared"
DEFAULT_REMOTE_PATH="/"
CONFIG_FILE="$HOME/.rclone_sync_config"

# Function to print colored output
print_color() {
    echo -e "${1}${2}${NC}"
}

# Function to show usage
show_usage() {
    print_color $BLUE "=== Flexible Rclone OneDrive Sync Script ==="
    echo ""
    echo "Usage: $0 [local_path] [remote_path] [options]"
    echo ""
    echo "Options:"
    echo "  -h, --help          Show this help message"
    echo "  -c, --config        Interactive configuration"
    echo "  -d, --dry-run       Show what would be synced without actually syncing"
    echo "  -v, --verbose       Verbose output"
    echo "  -u, --upload-only   Only upload (don't download)"
    echo "  -s, --stats         Show transfer stats"
    echo "  --delete            Delete files on destination that don't exist on source"
    echo "  --exclude PATTERN   Exclude files matching pattern"
    echo ""
    echo "Examples:"
    echo "  $0                                    # Use saved/default paths"
    echo "  $0 /sdcard/DCIM /Photos              # Sync DCIM to Photos folder"
    echo "  $0 --config                          # Interactive setup"
    echo "  $0 -d                                # Dry run with saved paths"
    echo "  $0 --exclude '*.tmp' ~/Documents     # Exclude temp files"
}

# Function for interactive configuration
interactive_config() {
    print_color $BLUE "=== Interactive Configuration ==="
    echo ""
    
    # Get remote name
    echo -n "Enter your OneDrive remote name [$DEFAULT_REMOTE_NAME]: "
    read remote_name
    remote_name=${remote_name:-$DEFAULT_REMOTE_NAME}
    
    # Get local path
    echo -n "Enter default local path [$DEFAULT_LOCAL_PATH]: "
    read local_path
    local_path=${local_path:-$DEFAULT_LOCAL_PATH}
    
    # Get remote path
    echo -n "Enter default remote path [$DEFAULT_REMOTE_PATH]: "
    read remote_path
    remote_path=${remote_path:-$DEFAULT_REMOTE_PATH}
    
    # Save configuration
    cat > "$CONFIG_FILE" << EOF
REMOTE_NAME="$remote_name"
LOCAL_PATH="$local_path"
REMOTE_PATH="$remote_path"
EOF
    
    print_color $GREEN "Configuration saved to $CONFIG_FILE"
    echo ""
    
    # Ask if user wants to test connection
    echo -n "Test connection to OneDrive? (y/n): "
    read test_conn
    if [[ $test_conn =~ ^[Yy]$ ]]; then
        print_color $YELLOW "Testing connection..."
        rclone lsd "$remote_name:"
    fi
}

# Function to load configuration
load_config() {
    if [[ -f "$CONFIG_FILE" ]]; then
        source "$CONFIG_FILE"
    else
        REMOTE_NAME="$DEFAULT_REMOTE_NAME"
        LOCAL_PATH="$DEFAULT_LOCAL_PATH"
        REMOTE_PATH="$DEFAULT_REMOTE_PATH"
    fi
}

# Function to validate paths
validate_paths() {
    if [[ ! -d "$1" ]]; then
        print_color $RED "Error: Local path '$1' does not exist!"
        exit 1
    fi
    
    # Test remote connection
    if ! rclone lsd "$REMOTE_NAME:" >/dev/null 2>&1; then
        print_color $RED "Error: Cannot connect to remote '$REMOTE_NAME'"
        print_color $YELLOW "Run: $0 --config to setup or check your rclone configuration"
        exit 1
    fi
}

# Function to perform sync
perform_sync() {
    local local_dir="$1"
    local remote_dir="$2"
    local rclone_args="$3"
    
    print_color $BLUE "=== Starting Sync ==="
    echo "Local:  $local_dir"
    echo "Remote: $REMOTE_NAME:$remote_dir"
    echo ""
    
    # Build rclone command
    local cmd="rclone sync \"$local_dir\" \"$REMOTE_NAME:$remote_dir\" $rclone_args"
    
    if [[ $DRY_RUN == true ]]; then
        cmd="$cmd --dry-run"
        print_color $YELLOW "DRY RUN MODE - No files will be transferred"
        echo ""
    fi
    
    print_color $YELLOW "Executing: $cmd"
    echo ""
    
    # Execute the command
    eval $cmd
    
    local exit_code=$?
    if [[ $exit_code -eq 0 ]]; then
        print_color $GREEN "✓ Sync completed successfully!"
    else
        print_color $RED "✗ Sync failed with exit code: $exit_code"
        exit $exit_code
    fi
}

# Parse command line arguments
DRY_RUN=false
VERBOSE=false
UPLOAD_ONLY=false
SHOW_STATS=false
DELETE_FILES=false
EXCLUDE_PATTERN=""
LOCAL_ARG=""
REMOTE_ARG=""

while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_usage
            exit 0
            ;;
        -c|--config)
            interactive_config
            exit 0
            ;;
        -d|--dry-run)
            DRY_RUN=true
            shift
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        -u|--upload-only)
            UPLOAD_ONLY=true
            shift
            ;;
        -s|--stats)
            SHOW_STATS=true
            shift
            ;;
        --delete)
            DELETE_FILES=true
            shift
            ;;
        --exclude)
            EXCLUDE_PATTERN="$2"
            shift 2
            ;;
        *)
            if [[ -z "$LOCAL_ARG" ]]; then
                LOCAL_ARG="$1"
            elif [[ -z "$REMOTE_ARG" ]]; then
                REMOTE_ARG="$1"
            else
                print_color $RED "Error: Unknown argument '$1'"
                show_usage
                exit 1
            fi
            shift
            ;;
    esac
done

# Load configuration
load_config

# Set paths
SYNC_LOCAL_PATH="${LOCAL_ARG:-$LOCAL_PATH}"
SYNC_REMOTE_PATH="${REMOTE_ARG:-$REMOTE_PATH}"

# Expand tilde in paths
SYNC_LOCAL_PATH="${SYNC_LOCAL_PATH/#\~/$HOME}"

# Build rclone arguments
RCLONE_ARGS="--progress"

if [[ $VERBOSE == true ]]; then
    RCLONE_ARGS="$RCLONE_ARGS -v"
fi

if [[ $SHOW_STATS == true ]]; then
    RCLONE_ARGS="$RCLONE_ARGS --stats 1s"
fi

if [[ $DELETE_FILES == true ]]; then
    RCLONE_ARGS="$RCLONE_ARGS --delete-after"
fi

if [[ -n "$EXCLUDE_PATTERN" ]]; then
    RCLONE_ARGS="$RCLONE_ARGS --exclude '$EXCLUDE_PATTERN'"
fi

# Additional safety options
RCLONE_ARGS="$RCLONE_ARGS --transfers 4 --checkers 8 --retries 3"

# Validate paths and connection
validate_paths "$SYNC_LOCAL_PATH"

# Show current configuration
print_color $BLUE "=== Current Configuration ==="
echo "Remote Name: $REMOTE_NAME"
echo "Local Path:  $SYNC_LOCAL_PATH"
echo "Remote Path: $SYNC_REMOTE_PATH"
echo "Arguments:   $RCLONE_ARGS"
echo ""

# Confirm before sync (unless dry run)
if [[ $DRY_RUN == false ]]; then
    echo -n "Proceed with sync? (y/n): "
    read confirm
    if [[ ! $confirm =~ ^[Yy]$ ]]; then
        print_color $YELLOW "Sync cancelled."
        exit 0
    fi
fi

# Perform the sync
perform_sync "$SYNC_LOCAL_PATH" "$SYNC_REMOTE_PATH" "$RCLONE_ARGS"

# Save current paths as defaults for next time
cat > "$CONFIG_FILE" << EOF
REMOTE_NAME="$REMOTE_NAME"
LOCAL_PATH="$SYNC_LOCAL_PATH"
REMOTE_PATH="$SYNC_REMOTE_PATH"
EOF

print_color $GREEN "Paths saved as defaults for next sync."

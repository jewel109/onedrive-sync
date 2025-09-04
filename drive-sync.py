#!/usr/bin/env python3
"""
Object-Oriented Rclone OneDrive Sync Script for Termux
A flexible and extensible sync solution using OOP principles
"""

import os
import sys
import json
import argparse
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from abc import ABC, abstractmethod
import logging
from dataclasses import dataclass
from enum import Enum


class SyncMode(Enum):
    """Enumeration for different sync modes"""
    SYNC = "sync"
    COPY = "copy"
    MOVE = "move"
    MIRROR = "mirror"


class LogLevel(Enum):
    """Enumeration for log levels"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


@dataclass
class SyncConfig:
    """Data class to hold sync configuration"""
    remote_name: str = "onedrive"
    local_path: str = ""
    remote_path: str = "/"
    sync_mode: SyncMode = SyncMode.SYNC
    dry_run: bool = False
    verbose: bool = False
    delete_files: bool = False
    exclude_patterns: List[str] = None
    transfers: int = 4
    checkers: int = 8
    retries: int = 3
    
    def __post_init__(self):
        if self.exclude_patterns is None:
            self.exclude_patterns = []
        if not self.local_path:
            self.local_path = str(Path.home() / "storage" / "shared")


class ColorOutput:
    """Utility class for colored console output"""
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    BLUE = '\033[0;34m'
    PURPLE = '\033[0;35m'
    CYAN = '\033[0;36m'
    NC = '\033[0m'  # No Color
    
    @classmethod
    def print(cls, message: str, color: str = NC) -> None:
        """Print colored message"""
        print(f"{color}{message}{cls.NC}")
    
    @classmethod
    def success(cls, message: str) -> None:
        cls.print(f"✓ {message}", cls.GREEN)
    
    @classmethod
    def error(cls, message: str) -> None:
        cls.print(f"✗ {message}", cls.RED)
    
    @classmethod
    def warning(cls, message: str) -> None:
        cls.print(f"⚠ {message}", cls.YELLOW)
    
    @classmethod
    def info(cls, message: str) -> None:
        cls.print(f"ℹ {message}", cls.BLUE)


class ConfigManager:
    """Manages configuration persistence"""
    
    def __init__(self, config_path: str = None):
        self.config_path = config_path or str(Path.home() / ".rclone_sync_config.json")
    
    def save_config(self, config: SyncConfig) -> bool:
        """Save configuration to file"""
        try:
            config_dict = {
                'remote_name': config.remote_name,
                'local_path': config.local_path,
                'remote_path': config.remote_path,
                'sync_mode': config.sync_mode.value,
                'exclude_patterns': config.exclude_patterns,
                'transfers': config.transfers,
                'checkers': config.checkers,
                'retries': config.retries
            }
            
            with open(self.config_path, 'w') as f:
                json.dump(config_dict, f, indent=2)
            return True
        except Exception as e:
            ColorOutput.error(f"Failed to save config: {e}")
            return False
    
    def load_config(self) -> SyncConfig:
        """Load configuration from file"""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r') as f:
                    config_dict = json.load(f)
                
                config = SyncConfig()
                config.remote_name = config_dict.get('remote_name', config.remote_name)
                config.local_path = config_dict.get('local_path', config.local_path)
                config.remote_path = config_dict.get('remote_path', config.remote_path)
                config.sync_mode = SyncMode(config_dict.get('sync_mode', SyncMode.SYNC.value))
                config.exclude_patterns = config_dict.get('exclude_patterns', [])
                config.transfers = config_dict.get('transfers', 4)
                config.checkers = config_dict.get('checkers', 8)
                config.retries = config_dict.get('retries', 3)
                
                return config
        except Exception as e:
            ColorOutput.warning(f"Could not load config: {e}")
        
        return SyncConfig()


class RcloneValidator:
    """Validates rclone setup and connectivity"""
    
    @staticmethod
    def check_rclone_installed() -> bool:
        """Check if rclone is installed"""
        try:
            subprocess.run(['rclone', 'version'], 
                         capture_output=True, check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False
    
    @staticmethod
    def validate_remote(remote_name: str) -> bool:
        """Validate remote connection"""
        try:
            result = subprocess.run(['rclone', 'lsd', f'{remote_name}:'],
                                  capture_output=True, check=True)
            return True
        except subprocess.CalledProcessError:
            return False
    
    @staticmethod
    def validate_local_path(path: str) -> bool:
        """Validate local path exists"""
        return os.path.exists(os.path.expanduser(path))


class SyncStrategy(ABC):
    """Abstract base class for sync strategies"""
    
    @abstractmethod
    def build_command(self, config: SyncConfig, local_path: str, remote_path: str) -> List[str]:
        """Build rclone command for this strategy"""
        pass


class StandardSyncStrategy(SyncStrategy):
    """Standard sync strategy using rclone sync"""
    
    def build_command(self, config: SyncConfig, local_path: str, remote_path: str) -> List[str]:
        cmd = ['rclone', config.sync_mode.value, local_path, f'{config.remote_name}:{remote_path}']
        
        # Add common flags
        cmd.extend(['--progress', f'--transfers={config.transfers}', 
                   f'--checkers={config.checkers}', f'--retries={config.retries}'])
        
        if config.verbose:
            cmd.append('-v')
        
        if config.dry_run:
            cmd.append('--dry-run')
        
        if config.delete_files:
            cmd.append('--delete-after')
        
        # Add exclude patterns
        for pattern in config.exclude_patterns:
            cmd.extend(['--exclude', pattern])
        
        return cmd


class InteractiveSyncStrategy(SyncStrategy):
    """Interactive sync strategy with user prompts"""
    
    def build_command(self, config: SyncConfig, local_path: str, remote_path: str) -> List[str]:
        cmd = ['rclone', config.sync_mode.value, local_path, f'{config.remote_name}:{remote_path}']
        cmd.extend(['--interactive', '--progress'])
        return cmd


class RcloneSync:
    """Main sync orchestrator class"""
    
    def __init__(self, config_manager: ConfigManager = None, 
                 sync_strategy: SyncStrategy = None):
        self.config_manager = config_manager or ConfigManager()
        self.sync_strategy = sync_strategy or StandardSyncStrategy()
        self.validator = RcloneValidator()
        self._setup_logging()
    
    def _setup_logging(self) -> None:
        """Setup logging configuration"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[logging.StreamHandler()]
        )
        self.logger = logging.getLogger(__name__)
    
    def interactive_config(self) -> SyncConfig:
        """Interactive configuration setup"""
        ColorOutput.info("=== Interactive Configuration ===")
        
        config = self.config_manager.load_config()
        
        # Get remote name
        remote_name = input(f"Enter OneDrive remote name [{config.remote_name}]: ").strip()
        config.remote_name = remote_name or config.remote_name
        
        # Get local path
        local_path = input(f"Enter default local path [{config.local_path}]: ").strip()
        config.local_path = local_path or config.local_path
        
        # Get remote path
        remote_path = input(f"Enter default remote path [{config.remote_path}]: ").strip()
        config.remote_path = remote_path or config.remote_path
        
        # Get sync mode
        print("\nAvailable sync modes:")
        for mode in SyncMode:
            print(f"  {mode.value}")
        sync_mode = input(f"Enter sync mode [{config.sync_mode.value}]: ").strip()
        if sync_mode and sync_mode in [mode.value for mode in SyncMode]:
            config.sync_mode = SyncMode(sync_mode)
        
        # Save configuration
        if self.config_manager.save_config(config):
            ColorOutput.success("Configuration saved successfully!")
        
        # Test connection
        test_conn = input("Test connection to OneDrive? (y/n): ").strip().lower()
        if test_conn.startswith('y'):
            if self.test_connection(config.remote_name):
                ColorOutput.success("Connection test successful!")
            else:
                ColorOutput.error("Connection test failed!")
        
        return config
    
    def test_connection(self, remote_name: str) -> bool:
        """Test connection to remote"""
        ColorOutput.info("Testing connection...")
        return self.validator.validate_remote(remote_name)
    
    def validate_setup(self, config: SyncConfig) -> Tuple[bool, List[str]]:
        """Validate entire setup"""
        errors = []
        
        # Check rclone installation
        if not self.validator.check_rclone_installed():
            errors.append("rclone is not installed or not in PATH")
        
        # Check local path
        if not self.validator.validate_local_path(config.local_path):
            errors.append(f"Local path does not exist: {config.local_path}")
        
        # Check remote connection
        if not self.validator.validate_remote(config.remote_name):
            errors.append(f"Cannot connect to remote: {config.remote_name}")
        
        return len(errors) == 0, errors
    
    def sync(self, config: SyncConfig, local_path: str = None, 
             remote_path: str = None) -> bool:
        """Perform sync operation"""
        
        # Use provided paths or fall back to config
        sync_local = os.path.expanduser(local_path or config.local_path)
        sync_remote = remote_path or config.remote_path
        
        # Validate setup
        is_valid, errors = self.validate_setup(config)
        if not is_valid:
            for error in errors:
                ColorOutput.error(error)
            return False
        
        # Show sync information
        ColorOutput.info("=== Sync Information ===")
        print(f"Local Path:  {sync_local}")
        print(f"Remote Path: {config.remote_name}:{sync_remote}")
        print(f"Sync Mode:   {config.sync_mode.value}")
        print(f"Dry Run:     {config.dry_run}")
        
        # Confirm unless dry run
        if not config.dry_run:
            confirm = input("\nProceed with sync? (y/n): ").strip().lower()
            if not confirm.startswith('y'):
                ColorOutput.warning("Sync cancelled.")
                return False
        
        # Build and execute command
        try:
            cmd = self.sync_strategy.build_command(config, sync_local, sync_remote)
            ColorOutput.info(f"Executing: {' '.join(cmd)}")
            
            result = subprocess.run(cmd, check=True)
            
            if result.returncode == 0:
                ColorOutput.success("Sync completed successfully!")
                # Save current paths as defaults
                config.local_path = sync_local
                config.remote_path = sync_remote
                self.config_manager.save_config(config)
                return True
            else:
                ColorOutput.error(f"Sync failed with exit code: {result.returncode}")
                return False
                
        except subprocess.CalledProcessError as e:
            ColorOutput.error(f"Sync failed: {e}")
            return False
        except KeyboardInterrupt:
            ColorOutput.warning("Sync interrupted by user.")
            return False


def create_argument_parser() -> argparse.ArgumentParser:
    """Create command line argument parser"""
    parser = argparse.ArgumentParser(
        description="Object-Oriented Rclone OneDrive Sync Script",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 sync_onedrive.py --config                    # Interactive setup
  python3 sync_onedrive.py                             # Use saved defaults
  python3 sync_onedrive.py /sdcard/DCIM /Photos        # Sync specific paths
  python3 sync_onedrive.py --dry-run                   # Test run
  python3 sync_onedrive.py --exclude "*.tmp" --verbose # Exclude patterns
        """
    )
    
    parser.add_argument('local_path', nargs='?', help='Local path to sync from')
    parser.add_argument('remote_path', nargs='?', help='Remote path to sync to')
    
    parser.add_argument('-c', '--config', action='store_true',
                       help='Interactive configuration')
    parser.add_argument('-d', '--dry-run', action='store_true',
                       help='Show what would be synced without actually syncing')
    parser.add_argument('-v', '--verbose', action='store_true',
                       help='Verbose output')
    parser.add_argument('--delete', action='store_true',
                       help='Delete files on destination that don\'t exist on source')
    parser.add_argument('--exclude', action='append', default=[],
                       help='Exclude files matching pattern (can be used multiple times)')
    parser.add_argument('--mode', choices=[mode.value for mode in SyncMode],
                       default=SyncMode.SYNC.value, help='Sync mode')
    parser.add_argument('--remote-name', help='Override remote name')
    parser.add_argument('--test', action='store_true',
                       help='Test connection only')
    
    return parser


def main():
    """Main entry point"""
    parser = create_argument_parser()
    args = parser.parse_args()
    
    # Create sync orchestrator
    config_manager = ConfigManager()
    sync_orchestrator = RcloneSync(config_manager)
    
    # Handle interactive config
    if args.config:
        sync_orchestrator.interactive_config()
        return
    
    # Load configuration
    config = config_manager.load_config()
    
    # Override config with command line arguments
    if args.remote_name:
        config.remote_name = args.remote_name
    if args.dry_run:
        config.dry_run = True
    if args.verbose:
        config.verbose = True
    if args.delete:
        config.delete_files = True
    if args.exclude:
        config.exclude_patterns.extend(args.exclude)
    if args.mode:
        config.sync_mode = SyncMode(args.mode)
    
    # Handle test connection only
    if args.test:
        if sync_orchestrator.test_connection(config.remote_name):
            ColorOutput.success("Connection test successful!")
            sys.exit(0)
        else:
            ColorOutput.error("Connection test failed!")
            sys.exit(1)
    
    # Perform sync
    success = sync_orchestrator.sync(config, args.local_path, args.remote_path)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

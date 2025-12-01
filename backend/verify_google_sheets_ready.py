#!/usr/bin/env python3
"""
Verification script to check if Google Sheets access and operations are ready for testing.
This script checks:
1. All required imports and dependencies
2. Google Sheets access checking functionality
3. Code execution with write permissions
4. OAuth2 integration
5. Error logging
6. Access monitoring
"""

import sys
import os
from pathlib import Path

# Add the backend directory to the path
sys.path.insert(0, str(Path(__file__).parent))

def check_imports():
    """Check if all required modules can be imported"""
    print("=" * 60)
    print("1. CHECKING IMPORTS")
    print("=" * 60)
    
    issues = []
    
    # Check core imports
    try:
        from app.services.sheet_processor import SheetProcessor
        print("✓ SheetProcessor imported successfully")
    except Exception as e:
        issues.append(f"✗ SheetProcessor import failed: {e}")
        print(f"✗ SheetProcessor import failed: {e}")
    
    try:
        from app.services.code_executor import CodeExecutor
        print("✓ CodeExecutor imported successfully")
    except Exception as e:
        issues.append(f"✗ CodeExecutor import failed: {e}")
        print(f"✗ CodeExecutor import failed: {e}")
    
    try:
        from app.services.chat_engine import ChatEngine
        print("✓ ChatEngine imported successfully")
    except Exception as e:
        issues.append(f"✗ ChatEngine import failed: {e}")
        print(f"✗ ChatEngine import failed: {e}")
    
    try:
        from app.services.oauth2_service import OAuth2Service
        print("✓ OAuth2Service imported successfully")
    except Exception as e:
        issues.append(f"✗ OAuth2Service import failed: {e}")
        print(f"✗ OAuth2Service import failed: {e}")
    
    # Check Google API imports
    try:
        from googleapiclient.discovery import build
        from google.oauth2 import service_account
        print("✓ Google API libraries imported successfully")
    except ImportError as e:
        issues.append(f"✗ Google API libraries not available: {e}")
        print(f"✗ Google API libraries not available: {e}")
    
    return issues

def check_sheet_processor():
    """Check SheetProcessor functionality"""
    print("\n" + "=" * 60)
    print("2. CHECKING SHEET PROCESSOR")
    print("=" * 60)
    
    issues = []
    
    try:
        from app.services.sheet_processor import SheetProcessor
        processor = SheetProcessor()
        
        # Check if check_sheet_access method exists
        if hasattr(processor, 'check_sheet_access'):
            print("✓ check_sheet_access() method exists")
        else:
            issues.append("✗ check_sheet_access() method missing")
            print("✗ check_sheet_access() method missing")
        
        # Check if _get_service_account_email exists
        if hasattr(processor, '_get_service_account_email'):
            print("✓ _get_service_account_email() method exists")
        else:
            issues.append("✗ _get_service_account_email() method missing")
            print("✗ _get_service_account_email() method missing")
        
        # Check credentials path
        creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        if creds_path:
            if os.path.exists(creds_path):
                print(f"✓ Service account credentials file exists: {creds_path}")
            else:
                issues.append(f"✗ Service account credentials file not found: {creds_path}")
                print(f"✗ Service account credentials file not found: {creds_path}")
        else:
            print("⚠ GOOGLE_APPLICATION_CREDENTIALS not set (OAuth2 will be required)")
        
    except Exception as e:
        issues.append(f"✗ SheetProcessor check failed: {e}")
        print(f"✗ SheetProcessor check failed: {e}")
    
    return issues

def check_code_executor():
    """Check CodeExecutor functionality"""
    print("\n" + "=" * 60)
    print("3. CHECKING CODE EXECUTOR")
    print("=" * 60)
    
    issues = []
    
    try:
        from app.services.code_executor import CodeExecutor
        executor = CodeExecutor()
        
        # Check if get_sheets_service is mentioned in the code
        import inspect
        source = inspect.getsource(executor.execute_code)
        if "get_sheets_service" in source:
            print("✓ get_sheets_service() function is provided in code execution")
        else:
            issues.append("✗ get_sheets_service() not found in code executor")
            print("✗ get_sheets_service() not found in code executor")
        
        # Check for write scope
        if "spreadsheets" in source and "readonly" not in source.split("spreadsheets")[1].split("\n")[0]:
            print("✓ Write scope (spreadsheets) is configured")
        else:
            # Check more carefully
            if '"https://www.googleapis.com/auth/spreadsheets"' in source:
                print("✓ Write scope (spreadsheets) is configured")
            else:
                issues.append("⚠ Write scope might not be properly configured")
                print("⚠ Write scope might not be properly configured")
        
        # Check OAuth2 support
        if "oauth2" in source.lower() or "OAuth2" in source:
            print("✓ OAuth2 support is integrated")
        else:
            issues.append("⚠ OAuth2 support might be missing")
            print("⚠ OAuth2 support might be missing")
        
    except Exception as e:
        issues.append(f"✗ CodeExecutor check failed: {e}")
        print(f"✗ CodeExecutor check failed: {e}")
    
    return issues

def check_chat_engine():
    """Check ChatEngine functionality"""
    print("\n" + "=" * 60)
    print("4. CHECKING CHAT ENGINE")
    print("=" * 60)
    
    issues = []
    
    try:
        from app.services.chat_engine import ChatEngine
        engine = ChatEngine()
        
        # Check for access checking methods
        if hasattr(engine, 'check_and_notify_sheet_access'):
            print("✓ check_and_notify_sheet_access() method exists")
        else:
            issues.append("✗ check_and_notify_sheet_access() method missing")
            print("✗ check_and_notify_sheet_access() method missing")
        
        if hasattr(engine, '_log_admin_error'):
            print("✓ _log_admin_error() method exists")
        else:
            issues.append("✗ _log_admin_error() method missing")
            print("✗ _log_admin_error() method missing")
        
        # Check for access detection keywords
        import inspect
        source = inspect.getsource(engine.process_message)
        if "access_granted_keywords" in source:
            print("✓ Access granted keyword detection is implemented")
        else:
            issues.append("✗ Access granted keyword detection missing")
            print("✗ Access granted keyword detection missing")
        
    except Exception as e:
        issues.append(f"✗ ChatEngine check failed: {e}")
        print(f"✗ ChatEngine check failed: {e}")
    
    return issues

def check_llm_prompts():
    """Check LLM prompts for Google Sheets instructions"""
    print("\n" + "=" * 60)
    print("5. CHECKING LLM PROMPTS")
    print("=" * 60)
    
    issues = []
    
    try:
        from app.services.llm_engine import GeminiClient
        import inspect
        
        # Check if chat_with_sheet accepts sheet_access_info
        source = inspect.getsource(GeminiClient.chat_with_sheet)
        if "sheet_access_info" in source:
            print("✓ LLM accepts sheet_access_info parameter")
        else:
            issues.append("✗ LLM doesn't accept sheet_access_info parameter")
            print("✗ LLM doesn't accept sheet_access_info parameter")
        
        # Check if _build_chat_prompt includes access instructions
        prompt_source = inspect.getsource(GeminiClient._build_chat_prompt)
        if "GOOGLE SHEET ACCESS ISSUE" in prompt_source or "access" in prompt_source.lower():
            print("✓ LLM prompts include access instructions")
        else:
            issues.append("⚠ LLM prompts might not include access instructions")
            print("⚠ LLM prompts might not include access instructions")
        
        # Check for get_sheets_service in prompts
        if "get_sheets_service" in prompt_source:
            print("✓ LLM prompts include get_sheets_service() instructions")
        else:
            issues.append("✗ LLM prompts don't mention get_sheets_service()")
            print("✗ LLM prompts don't mention get_sheets_service()")
        
    except Exception as e:
        issues.append(f"✗ LLM prompts check failed: {e}")
        print(f"✗ LLM prompts check failed: {e}")
    
    return issues

def check_api_endpoints():
    """Check if API endpoints exist"""
    print("\n" + "=" * 60)
    print("6. CHECKING API ENDPOINTS")
    print("=" * 60)
    
    issues = []
    
    try:
        from app.api.routes import chat
        import inspect
        
        # Check for check_sheet_access endpoint
        source = inspect.getsource(chat)
        if "check-sheet-access" in source or "check_sheet_access" in source:
            print("✓ check-sheet-access endpoint exists")
        else:
            issues.append("✗ check-sheet-access endpoint missing")
            print("✗ check-sheet-access endpoint missing")
        
        # Check admin errors endpoint
        from app.api.routes import admin
        admin_source = inspect.getsource(admin)
        if "admin/errors" in admin_source or "admin_errors" in admin_source:
            print("✓ admin/errors endpoint exists")
        else:
            issues.append("✗ admin/errors endpoint missing")
            print("✗ admin/errors endpoint missing")
        
    except Exception as e:
        issues.append(f"✗ API endpoints check failed: {e}")
        print(f"✗ API endpoints check failed: {e}")
    
    return issues

def main():
    """Run all checks"""
    print("\n" + "=" * 60)
    print("GOOGLE SHEETS ACCESS & OPERATIONS VERIFICATION")
    print("=" * 60)
    print()
    
    all_issues = []
    
    # Run all checks
    all_issues.extend(check_imports())
    all_issues.extend(check_sheet_processor())
    all_issues.extend(check_code_executor())
    all_issues.extend(check_chat_engine())
    all_issues.extend(check_llm_prompts())
    all_issues.extend(check_api_endpoints())
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    critical_issues = [i for i in all_issues if i.startswith("✗")]
    warnings = [i for i in all_issues if i.startswith("⚠")]
    
    if not critical_issues:
        print("✓ All critical checks passed!")
        print("✓ Google Sheets access and operations are READY FOR TESTING")
    else:
        print(f"✗ Found {len(critical_issues)} critical issue(s):")
        for issue in critical_issues:
            print(f"  {issue}")
    
    if warnings:
        print(f"\n⚠ Found {len(warnings)} warning(s):")
        for warning in warnings:
            print(f"  {warning}")
    
    print("\n" + "=" * 60)
    print("TESTING RECOMMENDATIONS")
    print("=" * 60)
    print("1. Ensure GOOGLE_APPLICATION_CREDENTIALS is set to a valid service account JSON file")
    print("2. Share a test Google Sheet with the service account email")
    print("3. Test the /chat endpoint with a Google Sheet URL")
    print("4. Test access checking with /chat/{conversation_id}/check-sheet-access")
    print("5. Verify operations work by asking the LLM to add data to the sheet")
    print("6. Check admin logs at /admin/errors for any access issues")
    print()
    
    return len(critical_issues) == 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)





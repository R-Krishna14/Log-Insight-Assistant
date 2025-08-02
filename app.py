import streamlit as st
import pandas as pd
import json
import os
from datetime import datetime
from parser_utils import LogParser, Severity
import tempfile

# Configure Streamlit page
st.set_page_config(
    page_title="Log Insight Assistant (LIA)",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'parsed_results' not in st.session_state:
    st.session_state.parsed_results = None
if 'log_parser' not in st.session_state:
    st.session_state.log_parser = LogParser()

def main():
    st.title("🔍 Log Insight Assistant (LIA)")
    st.markdown("### Upload and analyze log files to identify errors, warnings, and get troubleshooting suggestions")
    
    # Sidebar for configuration
    with st.sidebar:
        st.header("Configuration")
        
        # File upload
        uploaded_file = st.file_uploader(
            "Choose a log file",
            type=['txt', 'log', 'json'],
            help="Upload .txt, .log, or .json files"
        )
        
        # Parsing options
        st.subheader("Parsing Options")
        enable_custom_patterns = st.checkbox("Enable custom error patterns", value=False)
        
        if enable_custom_patterns:
            custom_pattern = st.text_input(
                "Custom Error Pattern (regex)",
                placeholder="e.g., ERROR.*database.*connection"
            )
        
        # Output options
        st.subheader("Output Options")
        show_all_entries = st.checkbox("Show all log entries", value=False)
        max_entries_display = st.slider("Max entries to display", 10, 1000, 100)
    
    # Main content area
    if uploaded_file is not None:
        # Process the uploaded file
        with st.spinner("Parsing log file..."):
            # Save uploaded file temporarily
            with tempfile.NamedTemporaryFile(delete=False, suffix=f".{uploaded_file.name.split('.')[-1]}") as tmp_file:
                tmp_file.write(uploaded_file.getvalue())
                tmp_file_path = tmp_file.name
            
            try:
                # Parse the log file
                if enable_custom_patterns and custom_pattern:
                    # Add custom pattern temporarily
                    st.session_state.log_parser.patterns.add_custom_pattern('CUSTOM_ERROR', custom_pattern)
                
                log_entries = st.session_state.log_parser.parse_log_file(tmp_file_path)
                summary = st.session_state.log_parser.generate_summary(log_entries)
                st.session_state.parsed_results = {
                    'entries': log_entries,
                    'summary': summary,
                    'file_name': uploaded_file.name
                }
                
            except Exception as e:
                st.error(f"Error parsing log file: {str(e)}")
                return
            finally:
                # Clean up temporary file
                os.unlink(tmp_file_path)
        
        # Display results
        display_results(st.session_state.parsed_results, show_all_entries, max_entries_display)
    
    else:
        # Show sample usage
        st.info("👆 Please upload a log file to get started")
        
        # Sample log formats
        with st.expander("📋 Supported Log Formats"):
            st.markdown("""
            **Supported file types:** .txt, .log, .json
            
            **Sample log formats:**
            ```
            # Standard format
            2025-01-01 10:30:45 ERROR Failed to connect to database
            2025-01-01 10:30:46 WARN Connection timeout increased
            
            # JSON format
            {"timestamp": "2025-01-01T10:30:45", "level": "ERROR", "message": "Database connection failed"}
            
            # Custom format
            [ERROR] 2025-01-01 10:30:45 - Application crashed: NullPointerException
            ```
            """)

def display_results(results, show_all_entries, max_entries_display):
    """Display parsed log results"""
    if not results:
        return
    
    entries = results['entries']
    summary = results['summary']
    file_name = results['file_name']
    
    # Summary section
    st.header("📊 Summary")
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Entries", summary['total_entries'])
    with col2:
        st.metric("Critical Errors", summary['severity_counts'].get('CRITICAL', 0))
    with col3:
        st.metric("Errors", summary['severity_counts'].get('ERROR', 0))
    with col4:
        st.metric("Warnings", summary['severity_counts'].get('WARNING', 0))
    
    # Severity distribution chart
    if summary['severity_counts']:
        st.subheader("Severity Distribution")
        severity_df = pd.DataFrame([
            {'Severity': k, 'Count': v} for k, v in summary['severity_counts'].items()
        ])
        st.bar_chart(severity_df.set_index('Severity'))
    
    # Category breakdown
    if summary['category_counts']:
        st.subheader("Error Categories")
        category_df = pd.DataFrame([
            {'Category': k, 'Count': v} for k, v in summary['category_counts'].items()
        ])
        st.bar_chart(category_df.set_index('Category'))
    
    # Critical and Error entries
    critical_and_errors = [
        entry for entry in entries 
        if entry.severity in [Severity.CRITICAL, Severity.ERROR]
    ]
    
    if critical_and_errors:
        st.header("🚨 Critical Issues & Errors")
        
        for entry in critical_and_errors[:20]:  # Limit to first 20 critical/error entries
            severity_color = {
                Severity.CRITICAL: "🔴",
                Severity.ERROR: "🟡",
                Severity.WARNING: "🟠",
                Severity.INFO: "🔵"
            }.get(entry.severity, "⚪")
            
            with st.expander(f"{severity_color} {entry.severity.value} - {entry.category} ({entry.timestamp})"):
                st.code(entry.message)
                
                # Show troubleshooting suggestions
                suggestions = st.session_state.log_parser.get_troubleshooting_suggestions(entry)
                if suggestions:
                    st.subheader("💡 Troubleshooting Suggestions:")
                    for i, suggestion in enumerate(suggestions, 1):
                        st.write(f"{i}. {suggestion}")
    
    # All entries (if requested)
    if show_all_entries:
        st.header("📝 All Log Entries")
        
        # Filter options
        severity_filter = st.multiselect(
            "Filter by Severity",
            options=[s.value for s in Severity],
            default=[]
        )
        
        category_filter = st.multiselect(
            "Filter by Category",
            options=list(summary['category_counts'].keys()),
            default=[]
        )
        
        # Apply filters
        filtered_entries = entries
        if severity_filter:
            filtered_entries = [e for e in filtered_entries if e.severity.value in severity_filter]
        if category_filter:
            filtered_entries = [e for e in filtered_entries if e.category in category_filter]
        
        # Display filtered entries
        entries_to_show = filtered_entries[:max_entries_display]
        
        for entry in entries_to_show:
            severity_color = {
                Severity.CRITICAL: "🔴",
                Severity.ERROR: "🟡",
                Severity.WARNING: "🟠",
                Severity.INFO: "🔵"
            }.get(entry.severity, "⚪")
            
            st.write(f"{severity_color} **{entry.severity.value}** | {entry.timestamp} | {entry.category}")
            st.code(entry.message)
            st.divider()
    
    # Export options
    st.header("📤 Export Results")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("📄 Export to CSV"):
            csv_data = st.session_state.log_parser.export_to_csv(entries)
            st.download_button(
                label="Download CSV",
                data=csv_data,
                file_name=f"log_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )
    
    with col2:
        if st.button("📊 Export to JSON"):
            json_data = st.session_state.log_parser.export_to_json(entries)
            st.download_button(
                label="Download JSON",
                data=json_data,
                file_name=f"log_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json"
            )
    
    with col3:
        if st.button("📋 Generate Report"):
            report = generate_text_report(summary, critical_and_errors, file_name)
            st.download_button(
                label="Download Report",
                data=report,
                file_name=f"log_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                mime="text/plain"
            )

def generate_text_report(summary, critical_errors, file_name):
    """Generate a text report of the analysis"""
    report = f"""
LOG INSIGHT ASSISTANT - ANALYSIS REPORT
{'='*50}

File: {file_name}
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

SUMMARY
{'='*20}
Total Entries: {summary['total_entries']}

Severity Breakdown:
"""
    
    for severity, count in summary['severity_counts'].items():
        report += f"  {severity}: {count}\n"
    
    report += f"\nCategory Breakdown:\n"
    for category, count in summary['category_counts'].items():
        report += f"  {category}: {count}\n"
    
    if critical_errors:
        report += f"\nCRITICAL ISSUES & ERRORS\n{'='*30}\n"
        for i, entry in enumerate(critical_errors[:10], 1):  # Top 10 critical/error entries
            report += f"\n{i}. [{entry.severity.value}] {entry.timestamp}\n"
            report += f"   Category: {entry.category}\n"
            report += f"   Message: {entry.message}\n"
            
            suggestions = st.session_state.log_parser.get_troubleshooting_suggestions(entry)
            if suggestions:
                report += f"   Suggestions:\n"
                for suggestion in suggestions:
                    report += f"     - {suggestion}\n"
    
    report += f"\n\nEnd of Report\n"
    return report

if __name__ == "__main__":
    main()
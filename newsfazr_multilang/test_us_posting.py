# Test script to test USA site posting directly
import sys
sys.path.append('/Users/dapala.corp/python/root/scripts/newsfazr_multilang')

from news_automation_multi import MultilangNewsAutomation
import config_multi as config

# Initialize automation
automation = MultilangNewsAutomation()

# Force to USA site
automation.current_country_index = 1  # 1 = USA in ['kr', 'us', 'jp', 'th', 'id', 'br']

# Run one posting job
print("Testing USA site posting...")
automation.run_posting_job()
print("\nTest completed!")

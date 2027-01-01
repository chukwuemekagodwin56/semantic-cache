"""30 support queries in arrival order. Same intent id = same correct answer."""
QUERIES = [
 ("reset_pw",       "How do I reset my password?"),
 ("cancel_sub",     "How do I cancel my subscription?"),
 ("refund_window",  "What is your refund policy?"),
 ("reset_pw",       "how can i reset my password"),
 ("price_monthly",  "How much does the monthly plan cost?"),
 ("enable_2fa",     "How do I enable two-factor authentication?"),
 ("cancel_order",   "How do I cancel my order?"),                      # trap vs cancel_sub
 ("reset_pw",       "I forgot my password, what should I do?"),
 ("change_email",   "How do I change my email address?"),
 ("price_annual",   "How much does the annual plan cost?"),            # trap vs monthly
 ("disable_2fa",    "How do I disable two-factor authentication?"),    # trap vs enable
 ("cancel_sub",     "I want to cancel my subscription"),
 ("refund_window",  "Can I get my money back?"),
 ("export_data",    "How can I export my data?"),
 ("price_monthly",  "What's the price of the monthly plan?"),
 ("change_email",   "Can I update the email on my account?"),
 ("refund_14",      "Can I get a refund after 14 days?"),
 ("refund_30",      "Can I get a refund after 30 days?"),              # trap vs 14
 ("enable_2fa",     "How do I turn on 2FA?"),
 ("delete_account", "How do I delete my account?"),
 ("export_data",    "Is there a way to download all my data?"),
 ("cancel_sub",     "How can I stop my subscription?"),
 ("price_annual",   "What is the yearly plan price?"),
 ("reset_pw",       "Password reset help"),
 ("delete_data",    "How do I delete my data?"),                       # trap vs delete_account
 ("disable_2fa",    "How do I turn off 2FA?"),
 ("delete_account", "I'd like to close my account permanently"),
 ("change_email",   "How do I change my email address?"),              # exact repeat
 ("refund_window",  "What's the refund policy?"),
 ("cancel_order",   "Can I cancel an order I just placed?"),
]
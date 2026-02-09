"""
SaaS Data Generator

Generates realistic synthetic data for a B2B SaaS company, including:
- Customers and subscriptions
- Product usage data
- Support tickets
- NPS surveys
- Invoices

The data is designed to support churn prediction modeling with realistic
patterns and correlations between engagement and churn risk.
"""

import random
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import duckdb
import numpy as np
import pandas as pd
from faker import Faker
from loguru import logger

from data_generation.config import GenerationConfig


class SaaSDataGenerator:
    """Generates realistic synthetic SaaS data."""

    def __init__(self, config: Optional[GenerationConfig] = None):
        """Initialize the generator with configuration."""
        self.config = config or GenerationConfig()
        self.fake = Faker()
        Faker.seed(self.config.random_seed)
        np.random.seed(self.config.random_seed)
        random.seed(self.config.random_seed)

        # Storage for generated data
        self.customers_df: Optional[pd.DataFrame] = None
        self.subscriptions_df: Optional[pd.DataFrame] = None
        self.subscription_events_df: Optional[pd.DataFrame] = None
        self.product_usage_df: Optional[pd.DataFrame] = None
        self.support_tickets_df: Optional[pd.DataFrame] = None
        self.nps_surveys_df: Optional[pd.DataFrame] = None
        self.invoices_df: Optional[pd.DataFrame] = None

    def generate_all(self) -> dict[str, pd.DataFrame]:
        """Generate all data tables."""
        logger.info("Starting data generation...")

        self._generate_customers()
        self._generate_subscriptions()
        self._generate_subscription_events()
        self._generate_product_usage()
        self._generate_support_tickets()
        self._generate_nps_surveys()
        self._generate_invoices()

        logger.info("Data generation complete!")

        return {
            "customers": self.customers_df,
            "subscriptions": self.subscriptions_df,
            "subscription_events": self.subscription_events_df,
            "product_usage": self.product_usage_df,
            "support_tickets": self.support_tickets_df,
            "nps_surveys": self.nps_surveys_df,
            "invoices": self.invoices_df,
        }

    def _generate_customers(self) -> None:
        """Generate customer master data."""
        logger.info(f"Generating {self.config.num_customers} customers...")

        customers = []
        for i in range(self.config.num_customers):
            # Select industry and company size with weights
            industry = self._weighted_choice(self.config.industries)
            company_size = self._weighted_choice(self.config.company_sizes)

            # Generate signup date (weighted toward earlier dates for more history)
            days_range = (self.config.end_date - self.config.start_date).days
            # Use beta distribution to skew toward earlier dates
            days_offset = int(np.random.beta(2, 5) * days_range)
            signup_date = self.config.start_date + timedelta(days=days_offset)

            # Calculate churn probability based on factors
            base_churn_prob = self.config.churn_rate_annual / 12  # Monthly
            industry_modifier = industry["churn_modifier"]
            size_modifier = company_size["churn_modifier"]
            churn_probability = base_churn_prob * industry_modifier * size_modifier

            # Determine if customer has churned
            months_active = (self.config.end_date - signup_date).days / 30
            cumulative_churn_prob = 1 - (1 - churn_probability) ** months_active
            has_churned = random.random() < cumulative_churn_prob

            # If churned, determine churn date
            churn_date = None
            if has_churned:
                # Churn happens sometime between signup and end date
                min_days = 30  # At least 30 days before churn
                max_days = (self.config.end_date - signup_date).days
                if max_days > min_days:
                    churn_days = random.randint(min_days, max_days)
                    churn_date = signup_date + timedelta(days=churn_days)

            customers.append(
                {
                    "customer_id": f"CUST-{i+1:05d}",
                    "company_name": self.fake.company(),
                    "industry": industry["name"],
                    "company_size": company_size["name"],
                    "country": self.fake.country_code(),
                    "signup_date": signup_date,
                    "churn_date": churn_date,
                    "is_churned": has_churned,
                    "acquisition_channel": random.choice(
                        ["Organic", "Paid Search", "Referral", "Partner", "Outbound"]
                    ),
                    "customer_success_tier": random.choice(
                        ["Self-Serve", "Standard", "Premium", "Enterprise"]
                    ),
                    # Hidden attribute for correlation with usage
                    "_engagement_propensity": np.random.beta(5, 2),
                }
            )

        self.customers_df = pd.DataFrame(customers)
        logger.info(
            f"Generated {len(customers)} customers, "
            f"{sum(c['is_churned'] for c in customers)} churned"
        )

    def _generate_subscriptions(self) -> None:
        """Generate subscription data for each customer."""
        logger.info("Generating subscriptions...")

        subscriptions = []
        for _, customer in self.customers_df.iterrows():
            # Initial plan selection (weighted)
            plan = self._weighted_choice(self.config.plans)

            # MRR with some variation
            base_mrr = plan["base_mrr"]
            mrr_variation = np.random.uniform(0.8, 1.3)
            initial_mrr = round(base_mrr * mrr_variation, 2)

            # Subscription dates
            start_date = customer["signup_date"]
            end_date = customer["churn_date"] if customer["is_churned"] else None

            # Determine contract type
            contract_type = np.random.choice(
                ["Monthly", "Annual"],
                p=[0.4, 0.6],
            )

            subscriptions.append(
                {
                    "subscription_id": f"SUB-{customer['customer_id']}-001",
                    "customer_id": customer["customer_id"],
                    "plan_name": plan["name"],
                    "contract_type": contract_type,
                    "mrr": initial_mrr,
                    "start_date": start_date,
                    "end_date": end_date,
                    "status": "churned" if customer["is_churned"] else "active",
                    "seats": random.randint(1, 50),
                    "discount_percent": random.choice([0, 0, 0, 10, 15, 20]),
                }
            )

        self.subscriptions_df = pd.DataFrame(subscriptions)
        logger.info(f"Generated {len(subscriptions)} subscriptions")

    def _generate_subscription_events(self) -> None:
        """Generate MRR movement events (expansions, contractions, churn)."""
        logger.info("Generating subscription events...")

        events = []
        event_id = 0

        for _, sub in self.subscriptions_df.iterrows():
            customer = self.customers_df[
                self.customers_df["customer_id"] == sub["customer_id"]
            ].iloc[0]

            # Initial subscription event
            event_id += 1
            events.append(
                {
                    "event_id": f"EVT-{event_id:06d}",
                    "subscription_id": sub["subscription_id"],
                    "customer_id": sub["customer_id"],
                    "event_date": sub["start_date"],
                    "event_type": "new",
                    "mrr_change": sub["mrr"],
                    "mrr_before": 0,
                    "mrr_after": sub["mrr"],
                }
            )

            # Generate potential expansion/contraction events
            current_mrr = sub["mrr"]
            current_date = sub["start_date"] + timedelta(days=90)  # First 90 days stable
            end_date = sub["end_date"] or self.config.end_date

            while current_date < end_date:
                # Chance of event each quarter
                if random.random() < 0.15:  # 15% chance of change per quarter
                    engagement = customer["_engagement_propensity"]

                    if random.random() < engagement:
                        # Expansion more likely for engaged customers
                        change_pct = np.random.uniform(0.1, 0.4)
                        mrr_change = round(current_mrr * change_pct, 2)
                        event_type = "expansion"
                    else:
                        # Contraction
                        change_pct = np.random.uniform(0.1, 0.3)
                        mrr_change = -round(current_mrr * change_pct, 2)
                        event_type = "contraction"

                    event_id += 1
                    new_mrr = round(current_mrr + mrr_change, 2)
                    events.append(
                        {
                            "event_id": f"EVT-{event_id:06d}",
                            "subscription_id": sub["subscription_id"],
                            "customer_id": sub["customer_id"],
                            "event_date": current_date,
                            "event_type": event_type,
                            "mrr_change": mrr_change,
                            "mrr_before": current_mrr,
                            "mrr_after": new_mrr,
                        }
                    )
                    current_mrr = new_mrr

                current_date += timedelta(days=90)

            # Churn event if applicable
            if sub["status"] == "churned":
                event_id += 1
                events.append(
                    {
                        "event_id": f"EVT-{event_id:06d}",
                        "subscription_id": sub["subscription_id"],
                        "customer_id": sub["customer_id"],
                        "event_date": sub["end_date"],
                        "event_type": "churn",
                        "mrr_change": -current_mrr,
                        "mrr_before": current_mrr,
                        "mrr_after": 0,
                    }
                )

        self.subscription_events_df = pd.DataFrame(events)
        logger.info(f"Generated {len(events)} subscription events")

    def _generate_product_usage(self) -> None:
        """Generate daily product usage data."""
        logger.info("Generating product usage data...")

        usage_records = []

        for _, customer in self.customers_df.iterrows():
            engagement = customer["_engagement_propensity"]
            start = customer["signup_date"]
            end = customer["churn_date"] or self.config.end_date

            # Generate weekly aggregates (daily would be too much data)
            current_date = start
            while current_date <= end:
                # Base usage modified by engagement propensity
                base_logins = self.config.avg_logins_per_day * 7 * engagement
                base_features = int(self.config.avg_features_used * engagement)
                base_api_calls = int(self.config.avg_api_calls_per_day * 7 * engagement)

                # Add noise and trends
                # Usage tends to decline before churn
                if customer["is_churned"]:
                    days_to_churn = (customer["churn_date"] - current_date).days
                    if days_to_churn < 90:
                        decline_factor = max(0.2, days_to_churn / 90)
                        base_logins *= decline_factor
                        base_features = int(base_features * decline_factor)
                        base_api_calls = int(base_api_calls * decline_factor)

                # Weekly variation
                weekly_variation = np.random.uniform(0.7, 1.3)

                usage_records.append(
                    {
                        "customer_id": customer["customer_id"],
                        "week_start_date": current_date,
                        "total_logins": max(0, int(base_logins * weekly_variation)),
                        "unique_users": max(
                            1, int(np.random.uniform(1, 20) * engagement)
                        ),
                        "features_used": min(
                            self.config.max_features,
                            max(1, int(base_features * weekly_variation)),
                        ),
                        "api_calls": max(0, int(base_api_calls * weekly_variation)),
                        "session_duration_minutes": max(
                            5, int(np.random.normal(45, 15) * engagement)
                        ),
                        "pages_viewed": max(
                            10, int(np.random.normal(100, 30) * engagement)
                        ),
                    }
                )

                current_date += timedelta(days=7)

        self.product_usage_df = pd.DataFrame(usage_records)
        logger.info(f"Generated {len(usage_records)} usage records")

    def _generate_support_tickets(self) -> None:
        """Generate support ticket data."""
        logger.info("Generating support tickets...")

        tickets = []
        ticket_id = 0

        categories = [
            "Bug Report",
            "Feature Request",
            "How-To Question",
            "Billing Issue",
            "Account Access",
            "Integration Help",
            "Performance Issue",
        ]

        for _, customer in self.customers_df.iterrows():
            engagement = customer["_engagement_propensity"]
            start = customer["signup_date"]
            end = customer["churn_date"] or self.config.end_date

            # Customers with lower engagement often have more tickets
            # (they're struggling with the product)
            tickets_per_month = self.config.avg_tickets_per_year / 12
            ticket_modifier = 1.5 - engagement  # Lower engagement = more tickets

            months_active = (end - start).days / 30
            expected_tickets = int(months_active * tickets_per_month * ticket_modifier)

            for _ in range(max(0, expected_tickets)):
                ticket_id += 1
                created_date = self.fake.date_between(start_date=start, end_date=end)

                # Priority correlates with churn risk
                if customer["is_churned"] and random.random() < 0.3:
                    priority = "Critical"
                else:
                    priority = np.random.choice(
                        ["Low", "Medium", "High", "Critical"],
                        p=[0.3, 0.4, 0.2, 0.1],
                    )

                # Resolution time (worse for at-risk customers)
                base_resolution = self.config.avg_resolution_hours
                if customer["is_churned"]:
                    base_resolution *= 1.5  # Slower resolution for churned customers

                resolution_hours = max(1, np.random.exponential(base_resolution))

                is_escalated = random.random() < self.config.escalation_rate

                tickets.append(
                    {
                        "ticket_id": f"TKT-{ticket_id:06d}",
                        "customer_id": customer["customer_id"],
                        "created_date": created_date,
                        "category": random.choice(categories),
                        "priority": priority,
                        "status": "Closed",
                        "resolution_hours": round(resolution_hours, 1),
                        "is_escalated": is_escalated,
                        "satisfaction_score": (
                            random.randint(1, 5) if random.random() > 0.3 else None
                        ),
                    }
                )

        self.support_tickets_df = pd.DataFrame(tickets)
        logger.info(f"Generated {len(tickets)} support tickets")

    def _generate_nps_surveys(self) -> None:
        """Generate NPS survey responses."""
        logger.info("Generating NPS surveys...")

        surveys = []
        survey_id = 0

        for _, customer in self.customers_df.iterrows():
            engagement = customer["_engagement_propensity"]
            start = customer["signup_date"]
            end = customer["churn_date"] or self.config.end_date

            # Send survey every 90 days
            current_date = start + timedelta(days=30)  # First survey after 30 days

            while current_date <= end:
                # Only some customers respond
                if random.random() < 0.6:  # 60% response rate
                    survey_id += 1

                    # NPS score correlates with engagement and churn
                    base_score = self.config.avg_nps_score

                    # Adjust based on engagement
                    engagement_adjustment = (engagement - 0.5) * 4  # -2 to +2

                    # Declining score before churn
                    if customer["is_churned"]:
                        days_to_churn = (customer["churn_date"] - current_date).days
                        if days_to_churn < 60:
                            churn_adjustment = -3
                        elif days_to_churn < 120:
                            churn_adjustment = -1.5
                        else:
                            churn_adjustment = 0
                    else:
                        churn_adjustment = 0

                    # Calculate final score
                    score = base_score + engagement_adjustment + churn_adjustment
                    score += np.random.normal(0, self.config.nps_std_dev)
                    score = int(np.clip(score, 0, 10))

                    # Determine NPS category
                    if score >= 9:
                        category = "Promoter"
                    elif score >= 7:
                        category = "Passive"
                    else:
                        category = "Detractor"

                    surveys.append(
                        {
                            "survey_id": f"NPS-{survey_id:06d}",
                            "customer_id": customer["customer_id"],
                            "survey_date": current_date,
                            "score": score,
                            "category": category,
                            "has_comment": random.random() < 0.4,
                            "comment": (
                                self.fake.sentence() if random.random() < 0.4 else None
                            ),
                        }
                    )

                current_date += timedelta(days=self.config.nps_collection_frequency_days)

        self.nps_surveys_df = pd.DataFrame(surveys)
        logger.info(f"Generated {len(surveys)} NPS surveys")

    def _generate_invoices(self) -> None:
        """Generate invoice/billing data."""
        logger.info("Generating invoices...")

        invoices = []
        invoice_id = 0

        for _, sub in self.subscriptions_df.iterrows():
            customer = self.customers_df[
                self.customers_df["customer_id"] == sub["customer_id"]
            ].iloc[0]

            # Get MRR history for this subscription
            events = self.subscription_events_df[
                self.subscription_events_df["subscription_id"] == sub["subscription_id"]
            ].sort_values("event_date")

            current_mrr = sub["mrr"]
            start = sub["start_date"]
            end = sub["end_date"] or self.config.end_date

            # Generate monthly invoices
            current_date = start
            while current_date <= end:
                invoice_id += 1

                # Check if MRR changed
                mrr_at_date = events[events["event_date"] <= current_date]
                if len(mrr_at_date) > 0:
                    current_mrr = mrr_at_date.iloc[-1]["mrr_after"]

                # Payment behavior
                # Churned customers more likely to have payment issues
                if customer["is_churned"]:
                    days_to_churn = (
                        customer["churn_date"] - current_date
                    ).days if current_date < customer["churn_date"] else 0
                    if days_to_churn < 60:
                        payment_delay_prob = 0.4
                    else:
                        payment_delay_prob = 0.15
                else:
                    payment_delay_prob = 0.08

                if random.random() < payment_delay_prob:
                    payment_delay_days = random.randint(5, 30)
                    status = "Paid Late"
                else:
                    payment_delay_days = 0
                    status = "Paid"

                due_date = current_date
                payment_date = current_date + timedelta(days=payment_delay_days)

                invoices.append(
                    {
                        "invoice_id": f"INV-{invoice_id:06d}",
                        "customer_id": sub["customer_id"],
                        "subscription_id": sub["subscription_id"],
                        "invoice_date": current_date,
                        "due_date": due_date,
                        "payment_date": payment_date,
                        "amount": current_mrr,
                        "status": status,
                        "payment_method": random.choice(
                            ["Credit Card", "ACH", "Wire Transfer"]
                        ),
                    }
                )

                current_date += timedelta(days=30)

        self.invoices_df = pd.DataFrame(invoices)
        logger.info(f"Generated {len(invoices)} invoices")

    def _weighted_choice(self, options: list) -> dict:
        """Select an option based on weights."""
        weights = [o["weight"] for o in options]
        return random.choices(options, weights=weights, k=1)[0]

    def save_to_csv(self) -> None:
        """Save all dataframes to CSV files."""
        logger.info(f"Saving CSV files to {self.config.output_dir}...")

        # Remove internal columns before saving
        customers_export = self.customers_df.drop(columns=["_engagement_propensity"])

        dataframes = {
            "customers": customers_export,
            "subscriptions": self.subscriptions_df,
            "subscription_events": self.subscription_events_df,
            "product_usage": self.product_usage_df,
            "support_tickets": self.support_tickets_df,
            "nps_surveys": self.nps_surveys_df,
            "invoices": self.invoices_df,
        }

        for name, df in dataframes.items():
            filepath = self.config.output_dir / f"{name}.csv"
            df.to_csv(filepath, index=False)
            logger.info(f"  Saved {name}.csv ({len(df)} rows)")

    def save_to_duckdb(self) -> None:
        """Save all dataframes to DuckDB database."""
        logger.info(f"Saving to DuckDB at {self.config.database_path}...")

        # Remove internal columns before saving
        customers_export = self.customers_df.drop(columns=["_engagement_propensity"])

        conn = duckdb.connect(str(self.config.database_path))

        # Create raw schema
        conn.execute("CREATE SCHEMA IF NOT EXISTS raw")

        dataframes = {
            "customers": customers_export,
            "subscriptions": self.subscriptions_df,
            "subscription_events": self.subscription_events_df,
            "product_usage": self.product_usage_df,
            "support_tickets": self.support_tickets_df,
            "nps_surveys": self.nps_surveys_df,
            "invoices": self.invoices_df,
        }

        for name, df in dataframes.items():
            table_name = f"raw.{name}"
            conn.execute(f"DROP TABLE IF EXISTS {table_name}")
            conn.execute(f"CREATE TABLE {table_name} AS SELECT * FROM df")
            logger.info(f"  Created {table_name} ({len(df)} rows)")

        conn.close()
        logger.info("DuckDB database created successfully!")


def main():
    """Main entry point for data generation."""
    from rich.console import Console

    console = Console()

    console.print("\n[bold blue]Intelligent SaaS Analytics Platform[/bold blue]")
    console.print("[dim]Generating synthetic data...[/dim]\n")

    config = GenerationConfig()
    generator = SaaSDataGenerator(config)

    # Generate all data
    generator.generate_all()

    # Save to both formats
    generator.save_to_csv()
    generator.save_to_duckdb()

    # Print summary
    console.print("\n[bold green]Generation complete![/bold green]")
    console.print(f"\nFiles saved to: {config.output_dir}")
    console.print(f"Database saved to: {config.database_path}")

    # Quick stats
    console.print("\n[bold]Data Summary:[/bold]")
    console.print(f"  Customers: {len(generator.customers_df)}")
    console.print(
        f"  Churned: {generator.customers_df['is_churned'].sum()} "
        f"({generator.customers_df['is_churned'].mean():.1%})"
    )
    console.print(f"  Subscriptions: {len(generator.subscriptions_df)}")
    console.print(f"  Usage records: {len(generator.product_usage_df)}")
    console.print(f"  Support tickets: {len(generator.support_tickets_df)}")
    console.print(f"  NPS surveys: {len(generator.nps_surveys_df)}")
    console.print(f"  Invoices: {len(generator.invoices_df)}")


if __name__ == "__main__":
    main()

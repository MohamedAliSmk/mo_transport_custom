# Auto Freight Price Feature

## Overview
This feature automatically calculates and stores the freight price based on the container (nolon) and destination (territory) in both Car Entry and External Car Entry doctypes.

## Features Added

### 1. Hidden Auto Freight Price Field
- Added a hidden field `auto_freight_price` to both Car Entry and External Car Entry doctypes
- This field is automatically populated when the container (nolon) or destination (territory) changes
- The field is read-only and hidden from the user interface

### 2. Automatic Calculation
- When a user selects a container (nolon) and destination (territory), the system automatically:
  - Looks up the price from the Price List per Territory
  - Calculates the freight price based on the type (مقاول/مستخلص for Car Entry, مقاول for External Car Entry)
  - Populates both the `nolon_amount` field and the hidden `auto_freight_price` field

### 3. Price List Integration
- Uses the existing Price List per Territory system
- For Car Entry: Uses subcontractor_price_table for مقاول type, customer_price_table for مستخلص type
- For External Car Entry: Uses subcontractor_price_table (always مقاول type)

## Technical Implementation

### Database Changes
- Added `auto_freight_price` field to both doctypes
- Field is hidden and read-only
- Automatically calculated and stored

### Server-Side Logic
- Updated `calculate_amount_from_price_list()` method in both doctypes
- Added `get_auto_freight_price()` server method for debugging
- Auto freight price is set whenever the main calculation runs

### Client-Side Logic
- Updated JavaScript to handle the new field
- Auto freight price is set when the server returns calculation results
- Field is updated automatically when container or destination changes

## Usage

### For Users
1. Create a new Car Entry or External Car Entry
2. Select a container (nolon) from the dropdown
3. Select a destination (territory) from the dropdown
4. The freight price will be automatically calculated and displayed in the nolon_amount field
5. The auto freight price is stored in the hidden field for system use

### For Developers
- The auto freight price can be accessed via `doc.auto_freight_price`
- Server method `get_auto_freight_price()` can be called for debugging
- The field is automatically maintained by the existing calculation logic

## Benefits
- Ensures consistent pricing across the system
- Reduces manual data entry errors
- Provides audit trail of automatically calculated prices
- Maintains backward compatibility with existing functionality

## Notes
- The auto freight price field is hidden but can be made visible for debugging if needed
- The calculation uses the same logic as the existing price list system
- No changes to existing workflows are required

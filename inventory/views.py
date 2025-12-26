from django.shortcuts import render, redirect, get_object_or_404
from .models import Product, Order, Category
from .forms import ProductForm, OrderForm, CategoryForm, StyledUserCreationForm
from django.contrib import messages
from django.db.models import Sum, F, Count
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from datetime import datetime, timedelta
import json

# --- Authentication ---
def register(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = StyledUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)  # Auto login after register
            messages.success(request, f'Welcome {user.username}! Your account has been created.')
            return redirect('dashboard')
    else:
        form = StyledUserCreationForm()
    return render(request, 'registration/register.html', {'form': form})

@login_required
def dashboard(request):
    # Filter by current user
    user = request.user
    product_count = Product.objects.filter(user=user).count()
    order_count = Order.objects.filter(user=user).count()
    low_stock_count = Product.objects.filter(user=user, quantity__lt=10).count()
    
    recent_products = Product.objects.filter(user=user).order_by('-created_at')[:5]
    recent_orders = Order.objects.filter(user=user).order_by('-order_date')[:5]

    # Calculate revenue (user's orders only)
    all_orders = Order.objects.filter(user=user).select_related('product')
    total_revenue = sum(order.product.price * order.quantity for order in all_orders)

    # --- Chart Data ---
    
    # 1. Orders per day (Last 7 days) - user's orders
    today = datetime.now().date()
    last_7_days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    orders_per_day = []
    day_labels = []
    for day in last_7_days:
        count = Order.objects.filter(user=user, order_date__date=day).count()
        orders_per_day.append(count)
        day_labels.append(day.strftime('%b %d'))
    
    # 2. Category distribution (user's categories)
    categories = Category.objects.filter(user=user).annotate(product_count=Count('products'))
    category_labels = [cat.name for cat in categories]
    category_data = [cat.product_count for cat in categories]
    
    # 3. Top 5 best selling products (user's orders)
    top_products = Order.objects.filter(user=user).values('product__name').annotate(
        total_sold=Sum('quantity')
    ).order_by('-total_sold')[:5]
    top_product_labels = [p['product__name'] for p in top_products]
    top_product_data = [p['total_sold'] for p in top_products]

    context = {
        'product_count': product_count,
        'order_count': order_count,
        'low_stock_count': low_stock_count,
        'total_revenue': total_revenue,
        'recent_products': recent_products,
        'recent_orders': recent_orders,
        # Chart data as JSON
        'day_labels': json.dumps(day_labels),
        'orders_per_day': json.dumps(orders_per_day),
        'category_labels': json.dumps(category_labels),
        'category_data': json.dumps(category_data),
        'top_product_labels': json.dumps(top_product_labels),
        'top_product_data': json.dumps(top_product_data),
    }
    return render(request, 'inventory/dashboard.html', context)

# --- Products ---
@login_required
def product_list(request):
    # Only show current user's products
    products = Product.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'inventory/products.html', {'products': products})

@login_required
def product_create(request):
    if request.method == 'POST':
        form = ProductForm(request.POST, user=request.user)
        if form.is_valid():
            product = form.save(commit=False)
            product.user = request.user
            product.save()
            messages.success(request, 'Product created successfully!')
            return redirect('products')
    else:
        form = ProductForm(user=request.user)
    return render(request, 'inventory/product_form.html', {'form': form, 'title': 'Add New Product'})

@login_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk, user=request.user)  # Ensure ownership
    if request.method == 'POST':
        form = ProductForm(request.POST, instance=product, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Product updated successfully!')
            return redirect('products')
    else:
        form = ProductForm(instance=product, user=request.user)
    return render(request, 'inventory/product_form.html', {'form': form, 'title': 'Edit Product'})

@login_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk, user=request.user)  # Ensure ownership
    if request.method == 'POST':
        product.delete()
        messages.success(request, 'Product deleted successfully!')
        return redirect('products')
    return render(request, 'inventory/product_confirm_delete.html', {'product': product})

# --- Orders ---
@login_required
def order_list(request):
    # Only show current user's orders
    orders = Order.objects.filter(user=request.user).order_by('-order_date')
    return render(request, 'inventory/orders.html', {'orders': orders})

@login_required
def order_create(request):
    if request.method == 'POST':
        form = OrderForm(request.POST, user=request.user)
        if form.is_valid():
            order = form.save(commit=False)
            order.user = request.user 
            
            # Check stock BEFORE saving
            product = order.product
            if product.quantity >= order.quantity:
                # Decrease stock
                product.quantity -= order.quantity
                product.save()
                
                # Save order
                order.save()
                
                messages.success(request, 'Order placed successfully!')
                return redirect('orders')
            else:
                messages.error(request, f'Not enough stock! Only {product.quantity} left.')
    else:
        form = OrderForm(user=request.user)
    return render(request, 'inventory/order_form.html', {'form': form, 'title': 'Create New Order'})

@login_required
def order_update_status(request, pk, status):
    order = get_object_or_404(Order, pk=pk, user=request.user)  # Ensure ownership
    old_status = order.status
    
    # Valid status check
    valid_statuses = ['Pending', 'Completed', 'Cancelled']
    if status not in valid_statuses:
        messages.error(request, 'Invalid status!')
        return redirect('orders')
    
    # If cancelling an order that was NOT already cancelled, restore stock
    if status == 'Cancelled' and old_status != 'Cancelled':
        product = order.product
        product.quantity += order.quantity
        product.save()
        messages.warning(request, f'Order #{order.id} cancelled. {order.quantity} units returned to stock.')
    
    # If un-cancelling (e.g., Cancelled -> Pending/Completed), reduce stock again
    elif old_status == 'Cancelled' and status != 'Cancelled':
        product = order.product
        if product.quantity >= order.quantity:
            product.quantity -= order.quantity
            product.save()
        else:
            messages.error(request, f'Cannot change status. Not enough stock! Only {product.quantity} available.')
            return redirect('orders')
    
    # Update the status
    order.status = status
    order.save()
    
    if status == 'Completed':
        messages.success(request, f'Order #{order.id} marked as Completed!')
    elif status == 'Pending':
        messages.info(request, f'Order #{order.id} set to Pending.')
    
    return redirect('orders')

# --- Categories ---
@login_required
def category_list(request):
    # Only show current user's categories
    categories = Category.objects.filter(user=request.user)
    return render(request, 'inventory/categories.html', {'categories': categories})

@login_required
def category_create(request):
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save(commit=False)
            category.user = request.user
            category.save()
            messages.success(request, 'Category created successfully!')
            return redirect('categories')
    else:
        form = CategoryForm()
    return render(request, 'inventory/category_form.html', {'form': form, 'title': 'Add New Category'})

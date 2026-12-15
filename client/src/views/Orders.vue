<template>
  <div class="orders">
    <div class="page-header">
      <h2>{{ t('orders.title') }}</h2>
      <p>{{ t('orders.description') }}</p>
    </div>

    <!-- Restock orders: independent of the global filters, loaded once on mount -->
    <div class="card submitted-orders">
      <div class="card-header">
        <div>
          <h3 class="card-title">{{ t('submittedOrders.title') }} ({{ restockOrders.length }})</h3>
          <p class="card-subtitle">{{ t('submittedOrders.description') }}</p>
        </div>
      </div>
      <div v-if="restockLoading" class="loading">{{ t('common.loading') }}</div>
      <div v-else-if="restockError" class="error">{{ restockError }}</div>
      <div v-else-if="restockOrders.length === 0" class="submitted-empty">
        <p>{{ t('submittedOrders.empty') }}</p>
        <router-link to="/restocking" class="submitted-empty-link">{{ t('submittedOrders.goToRestocking') }}</router-link>
      </div>
      <div v-else class="table-container">
        <table class="orders-table">
          <thead>
            <tr>
              <th class="col-order-number">{{ t('submittedOrders.table.orderNumber') }}</th>
              <th class="col-date">{{ t('submittedOrders.table.orderDate') }}</th>
              <th class="col-items">{{ t('submittedOrders.table.items') }}</th>
              <th class="col-value">{{ t('submittedOrders.table.totalValue') }}</th>
              <th class="col-status">{{ t('submittedOrders.table.status') }}</th>
              <th class="col-lead">{{ t('submittedOrders.table.leadTime') }}</th>
              <th class="col-date">{{ t('submittedOrders.table.expectedDelivery') }}</th>
              <th class="col-lead">{{ t('submittedOrders.table.daysRemaining') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="order in restockOrderRows" :key="order.id">
              <td class="col-order-number"><strong>{{ order.order_number }}</strong></td>
              <td class="col-date">{{ formatDate(order.order_date) }}</td>
              <td class="col-items">
                <details class="items-details">
                  <summary class="items-summary">
                    {{ t('orders.itemsCount', { count: order.items.length }) }}
                  </summary>
                  <div class="items-dropdown">
                    <div v-for="item in order.items" :key="item.item_sku" class="item-entry">
                      <span class="item-name">{{ translateProductName(item.item_name) }}</span>
                      <span class="item-meta">
                        {{ item.item_sku }} &middot; {{ t('orders.quantity') }}: {{ item.quantity }} @ {{ formatMoneyPrecise(item.unit_cost) }}
                      </span>
                    </div>
                  </div>
                </details>
              </td>
              <td class="col-value"><strong>{{ formatMoney(order.total_value) }}</strong></td>
              <td class="col-status">
                <span :class="['badge', getOrderStatusClass(order.status)]">
                  {{ translateStatus(order.status) }}
                </span>
              </td>
              <td class="col-lead">{{ t('submittedOrders.leadTimeDays', { count: order.lead_time_days }) }}</td>
              <td class="col-date">{{ formatDate(order.expected_delivery) }}</td>
              <td class="col-lead">
                <span :class="['days-remaining', order.daysRemainingClass]">{{ order.daysRemainingLabel }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="stats-grid">
        <div class="stat-card success">
          <div class="stat-label">{{ t('status.delivered') }}</div>
          <div class="stat-value">{{ getOrdersByStatus('Delivered').length }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('status.shipped') }}</div>
          <div class="stat-value">{{ getOrdersByStatus('Shipped').length }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('status.processing') }}</div>
          <div class="stat-value">{{ getOrdersByStatus('Processing').length }}</div>
        </div>
        <div class="stat-card danger">
          <div class="stat-label">{{ t('status.backordered') }}</div>
          <div class="stat-value">{{ getOrdersByStatus('Backordered').length }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('orders.allOrders') }} ({{ orders.length }})</h3>
        </div>
        <div class="table-container">
          <table class="orders-table">
            <thead>
              <tr>
                <th class="col-order-number">{{ t('orders.table.orderNumber') }}</th>
                <th class="col-customer">{{ t('orders.table.customer') }}</th>
                <th class="col-items">{{ t('orders.table.items') }}</th>
                <th class="col-status">{{ t('orders.table.status') }}</th>
                <th class="col-date">{{ t('orders.table.orderDate') }}</th>
                <th class="col-date">{{ t('orders.table.expectedDelivery') }}</th>
                <th class="col-value">{{ t('orders.table.totalValue') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="order in orders" :key="order.id">
                <td class="col-order-number"><strong>{{ order.order_number }}</strong></td>
                <td class="col-customer">{{ translateCustomerName(order.customer) }}</td>
                <td class="col-items">
                  <details class="items-details">
                    <summary class="items-summary">
                      {{ t('orders.itemsCount', { count: order.items.length }) }}
                    </summary>
                    <div class="items-dropdown">
                      <div v-for="(item, idx) in order.items" :key="idx" class="item-entry">
                        <span class="item-name">{{ translateProductName(item.name) }}</span>
                        <span class="item-meta">{{ t('orders.quantity') }}: {{ item.quantity }} @ {{ currencySymbol }}{{ item.unit_price }}</span>
                      </div>
                    </div>
                  </details>
                </td>
                <td class="col-status">
                  <span :class="['badge', getOrderStatusClass(order.status)]">
                    {{ t(`status.${order.status.toLowerCase()}`) }}
                  </span>
                </td>
                <td class="col-date">{{ formatDate(order.order_date) }}</td>
                <td class="col-date">{{ formatDate(order.expected_delivery) }}</td>
                <td class="col-value"><strong>{{ currencySymbol }}{{ order.total_value.toLocaleString() }}</strong></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted, watch, computed } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

export default {
  name: 'Orders',
  setup() {
    const { t, currentCurrency, translateProductName, translateCustomerName } = useI18n()

    const currencySymbol = computed(() => {
      return currentCurrency.value === 'JPY' ? '¥' : '$'
    })
    const loading = ref(true)
    const error = ref(null)
    const orders = ref([])

    // Submitted restock orders (from the Restocking tab). Not filtered by the global filters.
    const restockOrders = ref([])
    const restockLoading = ref(true)
    const restockError = ref(null)
    const today = ref(new Date())

    // Use shared filters
    const {
      selectedPeriod,
      selectedLocation,
      selectedCategory,
      selectedStatus,
      getCurrentFilters
    } = useFilters()

    const loadOrders = async () => {
      try {
        loading.value = true
        const filters = getCurrentFilters()
        const fetchedOrders = await api.getOrders(filters)

        // Sort orders by order_date (earliest first)
        orders.value = fetchedOrders.sort((a, b) => {
          const dateA = new Date(a.order_date)
          const dateB = new Date(b.order_date)
          return dateA - dateB
        })
      } catch (err) {
        error.value = 'Failed to load orders: ' + err.message
      } finally {
        loading.value = false
      }
    }

    // Watch for filter changes and reload data
    watch([selectedPeriod, selectedLocation, selectedCategory, selectedStatus], () => {
      loadOrders()
    })

    const getOrdersByStatus = (status) => {
      return orders.value.filter(order => order.status === status)
    }

    const getOrderStatusClass = (status) => {
      const statusMap = {
        'Delivered': 'success',
        'Shipped': 'info',
        'Processing': 'warning',
        'Backordered': 'danger',
        'Submitted': 'info'
      }
      return statusMap[status] || 'info'
    }

    const formatDate = (dateString) => {
      const { currentLocale } = useI18n()
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      const date = new Date(dateString)
      if (isNaN(date.getTime())) return '-'
      return date.toLocaleDateString(locale, {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
      })
    }

    const loadRestockOrders = async () => {
      try {
        restockLoading.value = true
        restockError.value = null
        restockOrders.value = await api.getRestockOrders()
        today.value = new Date()
      } catch (err) {
        restockError.value = `${t('submittedOrders.loadError')}: ${err.message}`
        console.error('Restock orders error:', err)
      } finally {
        restockLoading.value = false
      }
    }

    // Whole calendar days from today until the expected delivery date, both taken
    // at local midnight so the time of day does not matter. Math.round absorbs the
    // one-hour shift on DST changeover days. Returns null for an invalid date.
    const daysUntil = (dateString) => {
      const target = new Date(dateString)
      if (isNaN(target.getTime())) return null
      const startOfTarget = new Date(target.getFullYear(), target.getMonth(), target.getDate())
      const now = today.value
      const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate())
      return Math.round((startOfTarget - startOfToday) / 86400000)
    }

    const restockOrderRows = computed(() => {
      return restockOrders.value.map(order => {
        const days = daysUntil(order.expected_delivery)
        let daysRemainingLabel = '-'
        let daysRemainingClass = ''
        if (days !== null) {
          if (days > 0) {
            daysRemainingLabel = t('submittedOrders.daysRemaining', { count: days })
          } else if (days === 0) {
            daysRemainingLabel = t('submittedOrders.dueToday')
            daysRemainingClass = 'due'
          } else {
            daysRemainingLabel = t('submittedOrders.pastDue', { count: Math.abs(days) })
            daysRemainingClass = 'past-due'
          }
        }
        return { ...order, daysRemainingLabel, daysRemainingClass }
      })
    })

    const formatMoney = (amount) => formatCurrency(Number(amount) || 0, currentCurrency.value)
    const formatMoneyPrecise = (amount) => formatCurrencyWithDecimals(Number(amount) || 0, currentCurrency.value, 2)

    // Fall back to the raw status if there is no translation for it
    const translateStatus = (status) => {
      if (!status) return '-'
      const key = `status.${status.toLowerCase()}`
      const translated = t(key)
      return translated === key ? status : translated
    }

    onMounted(() => {
      loadOrders()
      loadRestockOrders()
    })

    return {
      t,
      loading,
      error,
      orders,
      getOrdersByStatus,
      getOrderStatusClass,
      formatDate,
      currencySymbol,
      translateProductName,
      translateCustomerName,
      restockOrders,
      restockOrderRows,
      restockLoading,
      restockError,
      formatMoney,
      formatMoneyPrecise,
      translateStatus
    }
  }
}
</script>

<style scoped>
/* Fixed table layout to prevent column shifting */
.orders-table {
  table-layout: fixed;
  width: 100%;
}

/* Column widths */
.col-order-number {
  width: 130px;
}

.col-customer {
  width: 180px;
}

.col-items {
  width: 200px;
}

.col-status {
  width: 130px;
}

.col-date {
  width: 140px;
}

.col-value {
  width: 120px;
}

.col-lead {
  width: 120px;
}

/* Submitted restock orders */
.card-subtitle {
  margin-top: 0.25rem;
  font-size: 0.813rem;
  color: #64748b;
}

.submitted-empty {
  text-align: center;
  padding: 2rem 1rem;
  color: #64748b;
  font-size: 0.938rem;
}

.submitted-empty-link {
  display: inline-block;
  margin-top: 0.5rem;
  color: #2563eb;
  font-weight: 600;
  text-decoration: none;
}

.submitted-empty-link:hover {
  text-decoration: underline;
}

.days-remaining {
  font-weight: 600;
  color: #0f172a;
}

.days-remaining.due {
  color: #ea580c;
}

.days-remaining.past-due {
  color: #dc2626;
}

/* Items details styling */
.items-details {
  position: relative;
}

.items-summary {
  cursor: pointer;
  color: #3b82f6;
  font-weight: 500;
  list-style: none;
  user-select: none;
  display: inline-block;
}

.items-summary::-webkit-details-marker {
  display: none;
}

.items-summary::before {
  content: '▶';
  display: inline-block;
  margin-right: 0.375rem;
  font-size: 0.75rem;
  transition: transform 0.2s;
}

.items-details[open] .items-summary::before {
  transform: rotate(90deg);
}

.items-summary:hover {
  color: #2563eb;
  text-decoration: underline;
}

/* Dropdown container */
.items-dropdown {
  position: absolute;
  top: 100%;
  left: 0;
  margin-top: 0.5rem;
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
  padding: 0.75rem;
  z-index: 10;
  min-width: 300px;
  max-width: 400px;
}

.item-entry {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding: 0.5rem;
  border-bottom: 1px solid #f1f5f9;
}

.item-entry:last-child {
  border-bottom: none;
}

.item-name {
  font-size: 0.875rem;
  font-weight: 500;
  color: #0f172a;
}

.item-meta {
  font-size: 0.813rem;
  color: #64748b;
}
</style>

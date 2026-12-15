<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div class="card budget-card">
      <div class="budget-row">
        <div class="budget-label-group">
          <label for="restock-budget-range" class="budget-label">{{ t('restocking.budgetLabel') }}</label>
          <div class="budget-value">{{ formatMoney(budget) }}</div>
        </div>
        <div class="budget-number">
          <span class="budget-number-prefix">$</span>
          <input
            type="number"
            class="budget-number-input"
            :min="BUDGET_MIN"
            :max="BUDGET_MAX"
            :step="BUDGET_STEP"
            :value="budget"
            :aria-label="t('restocking.budget')"
            @change="onBudgetNumberChange"
          />
        </div>
      </div>
      <input
        id="restock-budget-range"
        v-model.number="budget"
        type="range"
        class="budget-range"
        :min="BUDGET_MIN"
        :max="BUDGET_MAX"
        :step="BUDGET_STEP"
        :style="{ '--fill': budgetFillPercent + '%' }"
      />
      <div class="budget-scale">
        <span>{{ formatMoney(BUDGET_MIN) }}</span>
        <span>{{ formatMoney(BUDGET_MAX) }}</span>
      </div>
      <p class="budget-hint">{{ t('restocking.budgetHint') }}</p>
    </div>

    <div v-if="orderResult" class="order-banner success-banner">
      <div>
        <div class="banner-title">{{ t('restocking.orderPlaced', { orderNumber: orderResult.order_number }) }}</div>
        <div class="banner-detail">
          {{ t('restocking.orderPlacedDetail', { total: formatMoney(orderResult.total_value), date: formatDate(orderResult.expected_delivery) }) }}
        </div>
      </div>
      <router-link to="/orders" class="banner-link">{{ t('restocking.viewOrders') }}</router-link>
    </div>
    <div v-if="orderError" class="error">{{ orderError }}</div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else-if="recommendations">
      <div class="stats-grid restock-stats">
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.summary.budget') }}</div>
          <div class="stat-value">{{ formatMoney(recommendations.budget) }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.summary.recommendedTotal') }}</div>
          <div class="stat-value">{{ formatMoney(recommendations.total_cost) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.summary.remainingBudget') }}</div>
          <div class="stat-value">{{ formatMoney(recommendations.remaining_budget) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.summary.itemCount') }}</div>
          <div class="stat-value">{{ items.length }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.summary.longestLeadTime') }}</div>
          <div class="stat-value">
            {{ longestLeadTime === null ? '-' : t('restocking.days', { count: longestLeadTime }) }}
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">
            {{ t('restocking.recommendations') }} ({{ items.length }})
            <span v-if="isPending" class="updating">{{ t('restocking.updating') }}</span>
          </h3>
          <button
            type="button"
            class="place-order-btn"
            :disabled="!canPlaceOrder"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placingOrder') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="items.length === 0" class="empty-state">
          {{ recommendations.budget <= 0
            ? t('restocking.emptyZeroBudget', { amount: formatMoney(0) })
            : t('restocking.emptyNoItems') }}
        </div>
        <div v-else class="table-container" :class="{ stale: isPending }">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.demand') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.lineTotal') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in items" :key="item.item_sku">
                <td><strong>{{ item.item_sku }}</strong></td>
                <td>{{ translateProductName(item.item_name) }}</td>
                <td>
                  <span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span>
                </td>
                <td>{{ item.current_demand }} &rarr; <strong>{{ item.forecasted_demand }}</strong></td>
                <td>
                  <strong>{{ item.quantity }}</strong>
                  <span v-if="item.partial" class="quantity-of">
                    {{ t('restocking.of', { count: item.recommended_quantity }) }}
                  </span>
                  <span v-if="item.partial" class="badge warning partial-badge">{{ t('restocking.partial') }}</span>
                </td>
                <td class="num">{{ formatMoneyPrecise(item.unit_cost) }}</td>
                <td class="num"><strong>{{ formatMoneyPrecise(item.line_total) }}</strong></td>
                <td class="num">{{ t('restocking.days', { count: item.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_MIN = 0
const BUDGET_MAX = 5000
const BUDGET_STEP = 50
const BUDGET_DEFAULT = 2000
const DEBOUNCE_MS = 250

export default {
  name: 'Restocking',
  setup() {
    // Global filters (warehouse, category, ...) are intentionally not used here:
    // forecast data has no warehouse or category dimension.
    const { t, currentLocale, currentCurrency, translateProductName } = useI18n()

    const budget = ref(BUDGET_DEFAULT)
    const recommendations = ref(null)
    const loading = ref(true)
    const error = ref(null)
    const fetching = ref(false)
    const debouncePending = ref(false)

    const submitting = ref(false)
    const orderResult = ref(null)
    const orderError = ref(null)

    const items = computed(() => recommendations.value?.items ?? [])

    const longestLeadTime = computed(() => {
      if (items.value.length === 0) return null
      return Math.max(...items.value.map(item => item.lead_time_days))
    })

    // True while the slider has moved but the matching recommendations have not arrived yet
    const isPending = computed(() => debouncePending.value || fetching.value)

    // Only allow ordering when the table on screen matches the selected budget,
    // so the POSTed budget and items are exactly what the user is looking at.
    const canPlaceOrder = computed(() => {
      return items.value.length > 0 && !submitting.value && !isPending.value
    })

    const budgetFillPercent = computed(() => {
      return ((budget.value - BUDGET_MIN) / (BUDGET_MAX - BUDGET_MIN)) * 100
    })

    const formatMoney = (amount) => formatCurrency(Number(amount) || 0, currentCurrency.value)
    const formatMoneyPrecise = (amount) => formatCurrencyWithDecimals(Number(amount) || 0, currentCurrency.value, 2)

    const formatDate = (dateString) => {
      const date = new Date(dateString)
      if (isNaN(date.getTime())) return '-'
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return date.toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' })
    }

    // Stale-response guard: every request gets an increasing id, and a response is
    // applied only if it belongs to the most recent request. Responses that arrive
    // out of order (an older, slower request finishing last) are dropped.
    let latestRequestId = 0
    let debounceTimer = null

    const loadRecommendations = async (value) => {
      const requestId = ++latestRequestId
      fetching.value = true
      try {
        const data = await api.getRestockRecommendations(value)
        if (requestId !== latestRequestId) return
        recommendations.value = data
        error.value = null
      } catch (err) {
        if (requestId !== latestRequestId) return
        error.value = `${t('restocking.loadError')}: ${err.message}`
        console.error('Restock recommendations error:', err)
      } finally {
        if (requestId === latestRequestId) {
          fetching.value = false
          loading.value = false
        }
      }
    }

    // Debounce: while the slider is dragged, budget changes many times per second.
    // Restart a 250 ms timer on each change and fetch only once the value settles.
    watch(budget, (value) => {
      orderResult.value = null
      orderError.value = null
      if (debounceTimer) clearTimeout(debounceTimer)
      debouncePending.value = true
      debounceTimer = setTimeout(() => {
        debounceTimer = null
        debouncePending.value = false
        loadRecommendations(value)
      }, DEBOUNCE_MS)
    })

    // Number input: clamp to the slider range and snap to the slider step so both stay in sync
    const onBudgetNumberChange = (event) => {
      const raw = Number(event.target.value)
      const safe = Number.isFinite(raw) ? raw : BUDGET_MIN
      const snapped = Math.round(safe / BUDGET_STEP) * BUDGET_STEP
      const clamped = Math.min(BUDGET_MAX, Math.max(BUDGET_MIN, snapped))
      budget.value = clamped
      // Reflect the corrected value even when it equals the current budget (no watcher fires then)
      event.target.value = clamped
    }

    const extractErrorDetail = (err) => {
      const detail = err.response?.data?.detail
      if (typeof detail === 'string') return detail
      // FastAPI 422 responses carry a list of validation errors
      if (Array.isArray(detail)) return detail.map(d => d.msg).filter(Boolean).join('; ')
      return err.message
    }

    const placeOrder = async () => {
      if (!canPlaceOrder.value) return
      submitting.value = true
      orderResult.value = null
      orderError.value = null
      try {
        orderResult.value = await api.createRestockOrder({
          budget: recommendations.value.budget,
          items: items.value.map(item => ({ item_sku: item.item_sku, quantity: item.quantity }))
        })
      } catch (err) {
        orderError.value = `${t('restocking.orderError')}: ${extractErrorDetail(err)}`
        console.error('Restock order error:', err)
      } finally {
        submitting.value = false
      }
    }

    onMounted(() => loadRecommendations(budget.value))

    onBeforeUnmount(() => {
      if (debounceTimer) clearTimeout(debounceTimer)
      // Invalidate any in-flight request so it cannot write state after unmount
      latestRequestId++
    })

    return {
      t,
      BUDGET_MIN,
      BUDGET_MAX,
      BUDGET_STEP,
      budget,
      budgetFillPercent,
      recommendations,
      items,
      longestLeadTime,
      loading,
      error,
      isPending,
      canPlaceOrder,
      submitting,
      orderResult,
      orderError,
      formatMoney,
      formatMoneyPrecise,
      formatDate,
      onBudgetNumberChange,
      placeOrder,
      translateProductName
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: 1.25rem 1.5rem;
}

.budget-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 1rem;
  margin-bottom: 1rem;
}

.budget-label {
  display: block;
  color: #64748b;
  font-size: 0.875rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 0.375rem;
}

.budget-value {
  font-size: 2.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.budget-number {
  display: flex;
  align-items: center;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 0 0.5rem;
  background: white;
}

.budget-number:focus-within {
  border-color: #2563eb;
}

.budget-number-prefix {
  color: #64748b;
  font-size: 0.875rem;
}

.budget-number-input {
  width: 6rem;
  border: none;
  outline: none;
  padding: 0.5rem 0.25rem;
  font-size: 0.938rem;
  color: #0f172a;
  background: transparent;
}

.budget-range {
  --fill: 40%;
  width: 100%;
  height: 6px;
  appearance: none;
  -webkit-appearance: none;
  border-radius: 999px;
  background: linear-gradient(to right, #2563eb 0%, #2563eb var(--fill), #e2e8f0 var(--fill), #e2e8f0 100%);
  outline: none;
  cursor: pointer;
}

.budget-range::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: white;
  border: 2px solid #2563eb;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.15);
}

.budget-range::-moz-range-thumb {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: white;
  border: 2px solid #2563eb;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.15);
}

.budget-range:focus-visible::-webkit-slider-thumb {
  box-shadow: 0 0 0 4px #dbeafe;
}

.budget-scale {
  display: flex;
  justify-content: space-between;
  margin-top: 0.5rem;
  font-size: 0.75rem;
  color: #64748b;
}

.budget-hint {
  margin-top: 0.75rem;
  font-size: 0.813rem;
  color: #64748b;
}

.restock-stats {
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
}

.restock-stats .stat-value {
  font-size: 1.75rem;
}

.updating {
  margin-left: 0.5rem;
  font-size: 0.813rem;
  font-weight: 500;
  color: #64748b;
}

.table-container.stale {
  opacity: 0.6;
  transition: opacity 0.15s ease;
}

.num {
  text-align: right;
}

.quantity-of {
  margin-left: 0.25rem;
  color: #64748b;
  font-size: 0.813rem;
}

.partial-badge {
  margin-left: 0.5rem;
  padding: 0.125rem 0.5rem;
}

.place-order-btn {
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 0.5rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s ease;
}

.place-order-btn:hover:not(:disabled) {
  background: #1d4ed8;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.empty-state {
  text-align: center;
  padding: 2.5rem 1rem;
  color: #64748b;
  font-size: 0.938rem;
}

.order-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  padding: 1rem 1.25rem;
  border-radius: 8px;
  margin-bottom: 1.25rem;
}

.success-banner {
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  color: #065f46;
}

.banner-title {
  font-weight: 700;
  font-size: 0.938rem;
}

.banner-detail {
  font-size: 0.875rem;
  margin-top: 0.25rem;
}

.banner-link {
  color: #065f46;
  font-weight: 600;
  font-size: 0.875rem;
  white-space: nowrap;
}

.banner-link:hover {
  color: #047857;
}
</style>

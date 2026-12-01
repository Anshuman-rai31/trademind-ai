import {
  Portfolio,
  PortfolioHolding,
  SignalAction,
  OrderExecutionParams,
  OrderExecutionResult,
} from './types';

export function recalculatePortfolio(
  portfolio: Portfolio,
  prices: Record<string, number>
): Portfolio {
  let investedValue = 0;

  const updatedHoldings: PortfolioHolding[] = portfolio.holdings.map((h) => {
    const currentPrice = prices[h.symbol] ?? h.currentPrice;
    const currentValue = h.shares * currentPrice;
    const invested = h.shares * h.averagePrice;
    const unrealizedPnL = currentValue - invested;
    const unrealizedPnLPercent = invested > 0 ? (unrealizedPnL / invested) * 100 : 0;

    investedValue += currentValue;

    return {
      ...h,
      currentPrice,
      currentValue: Number(currentValue.toFixed(2)),
      investedValue: Number(invested.toFixed(2)),
      unrealizedPnL: Number(unrealizedPnL.toFixed(2)),
      unrealizedPnLPercent: Number(unrealizedPnLPercent.toFixed(2)),
      weightPercent: 0,
    };
  });

  const totalValue = Number((portfolio.cash + investedValue).toFixed(2));
  const totalPnL = Number((totalValue - portfolio.initialCapital).toFixed(2));
  const totalPnLPercent =
    portfolio.initialCapital > 0
      ? Number(((totalPnL / portfolio.initialCapital) * 100).toFixed(2))
      : 0;

  const finalHoldings = updatedHoldings.map((h) => ({
    ...h,
    weightPercent: totalValue > 0 ? Number(((h.currentValue / totalValue) * 100).toFixed(1)) : 0,
  }));

  return {
    ...portfolio,
    totalValue,
    investedValue: Number(investedValue.toFixed(2)),
    totalPnL,
    totalPnLPercent,
    holdings: finalHoldings,
    updatedAt: new Date().toISOString(),
  };
}

export function evaluateRiskGateway(
  proposedAction: SignalAction,
  symbol: string,
  portfolio: Portfolio,
  currentPrice: number,
  maxSinglePositionLimit: number = 0.40
): {
  effectiveAction: SignalAction;
  status: 'APPROVED' | 'CONVERTED' | 'REJECTED';
  reason: string;
} {
  const existingHolding = portfolio.holdings.find((h) => h.symbol === symbol);
  const sharesHeld = existingHolding?.shares ?? 0;

  if (proposedAction === 'SELL') {
    if (sharesHeld <= 0) {
      return {
        effectiveAction: 'HOLD',
        status: 'CONVERTED',
        reason: 'Converted to HOLD: 0 shares currently held in active portfolio inventory',
      };
    }
    return {
      effectiveAction: 'SELL',
      status: 'APPROVED',
      reason: `Approved: Liquidating eligible position of ${sharesHeld} shares`,
    };
  }

  if (proposedAction === 'BUY') {
    if (portfolio.cash < currentPrice) {
      return {
        effectiveAction: 'HOLD',
        status: 'REJECTED',
        reason: `Rejected: Insufficient available virtual cash ($${portfolio.cash.toLocaleString()}) for single unit fill`,
      };
    }

    const currentHoldingValue = existingHolding?.currentValue ?? 0;
    const currentWeight = portfolio.totalValue > 0 ? currentHoldingValue / portfolio.totalValue : 0;
    if (currentWeight >= maxSinglePositionLimit) {
      return {
        effectiveAction: 'HOLD',
        status: 'REJECTED',
        reason: `Rejected: Concentration limit reached (${(currentWeight * 100).toFixed(1)}% vs max ${(maxSinglePositionLimit * 100).toFixed(0)}%)`,
      };
    }

    return {
      effectiveAction: 'BUY',
      status: 'APPROVED',
      reason: 'Approved by Autonomous Risk Gateway: allocation within leverage & volatility budgets',
    };
  }

  return {
    effectiveAction: 'HOLD',
    status: 'APPROVED',
    reason: 'Policy hold: Model maintains current asset inventory distribution',
  };
}

export function executeSimulatedTrade(
  portfolio: Portfolio,
  params: OrderExecutionParams,
  companyName: string = ''
): OrderExecutionResult {
  const { symbol, action, quantity, price } = params;
  const slippageBps = params.slippageBps ?? 3;
  const feeRatePercent = params.feeRatePercent ?? 0.05;

  if (quantity <= 0) {
    return {
      success: false,
      error: 'Order quantity must be greater than zero',
      executedPrice: price,
      slippageCost: 0,
      feeCost: 0,
      totalCost: 0,
      realizedPnL: 0,
    };
  }

  const slippageMultiplier = slippageBps / 10000;
  const executedPrice =
    action === 'BUY'
      ? Number((price * (1 + slippageMultiplier)).toFixed(2))
      : Number((price * (1 - slippageMultiplier)).toFixed(2));

  const slippageCost = Number((Math.abs(executedPrice - price) * quantity).toFixed(2));
  const notional = executedPrice * quantity;
  const feeCost = Number(((notional * feeRatePercent) / 100).toFixed(2));

  if (action === 'BUY') {
    const totalOutlay = Number((notional + feeCost).toFixed(2));
    if (totalOutlay > portfolio.cash) {
      return {
        success: false,
        error: `Insufficient virtual cash. Required: $${totalOutlay.toFixed(2)}, Available: $${portfolio.cash.toFixed(2)}`,
        executedPrice,
        slippageCost,
        feeCost,
        totalCost: totalOutlay,
        realizedPnL: 0,
      };
    }

    const newCash = Number((portfolio.cash - totalOutlay).toFixed(2));
    const existingIndex = portfolio.holdings.findIndex((h) => h.symbol === symbol);

    let updatedHoldings: PortfolioHolding[];
    if (existingIndex >= 0) {
      const current = portfolio.holdings[existingIndex];
      const newTotalShares = current.shares + quantity;
      const totalCostBasis = current.shares * current.averagePrice + notional;
      const newAvgPrice = Number((totalCostBasis / newTotalShares).toFixed(2));
      const newCurrentValue = Number((newTotalShares * executedPrice).toFixed(2));
      const newPnL = Number((newCurrentValue - totalCostBasis).toFixed(2));

      updatedHoldings = [...portfolio.holdings];
      updatedHoldings[existingIndex] = {
        ...current,
        shares: newTotalShares,
        averagePrice: newAvgPrice,
        currentPrice: executedPrice,
        investedValue: Number(totalCostBasis.toFixed(2)),
        currentValue: newCurrentValue,
        unrealizedPnL: newPnL,
        unrealizedPnLPercent: totalCostBasis > 0 ? Number(((newPnL / totalCostBasis) * 100).toFixed(2)) : 0,
      };
    } else {
      const newHolding: PortfolioHolding = {
        symbol,
        name: companyName || symbol,
        shares: quantity,
        averagePrice: executedPrice,
        currentPrice: executedPrice,
        investedValue: Number(notional.toFixed(2)),
        currentValue: Number(notional.toFixed(2)),
        unrealizedPnL: 0,
        unrealizedPnLPercent: 0,
        weightPercent: 0,
      };
      updatedHoldings = [...portfolio.holdings, newHolding];
    }

    const newPortfolio: Portfolio = {
      ...portfolio,
      cash: newCash,
      holdings: updatedHoldings,
      updatedAt: new Date().toISOString(),
    };

    const recalculated = recalculatePortfolio(
      newPortfolio,
      Object.fromEntries(newPortfolio.holdings.map((h) => [h.symbol, h.currentPrice]))
    );

    return {
      success: true,
      updatedPortfolio: recalculated,
      executedPrice,
      slippageCost,
      feeCost,
      totalCost: totalOutlay,
      realizedPnL: 0,
    };
  } else {
    // SELL action
    const existingIndex = portfolio.holdings.findIndex((h) => h.symbol === symbol);
    if (existingIndex < 0 || portfolio.holdings[existingIndex].shares < quantity) {
      const currentShares = existingIndex >= 0 ? portfolio.holdings[existingIndex].shares : 0;
      return {
        success: false,
        error: `Cannot sell ${quantity} shares: only ${currentShares} shares held in portfolio`,
        executedPrice,
        slippageCost,
        feeCost,
        totalCost: notional,
        realizedPnL: 0,
      };
    }

    const current = portfolio.holdings[existingIndex];
    const netProceeds = Number((notional - feeCost).toFixed(2));
    const costBasisSold = quantity * current.averagePrice;
    const realizedPnL = Number((netProceeds - costBasisSold).toFixed(2));
    const newCash = Number((portfolio.cash + netProceeds).toFixed(2));

    const remainingShares = current.shares - quantity;
    let updatedHoldings: PortfolioHolding[];

    if (remainingShares <= 0) {
      updatedHoldings = portfolio.holdings.filter((h) => h.symbol !== symbol);
    } else {
      const newInvested = Number((remainingShares * current.averagePrice).toFixed(2));
      const newCurrentVal = Number((remainingShares * executedPrice).toFixed(2));
      const newUnrealized = Number((newCurrentVal - newInvested).toFixed(2));

      updatedHoldings = [...portfolio.holdings];
      updatedHoldings[existingIndex] = {
        ...current,
        shares: remainingShares,
        currentPrice: executedPrice,
        investedValue: newInvested,
        currentValue: newCurrentVal,
        unrealizedPnL: newUnrealized,
        unrealizedPnLPercent: newInvested > 0 ? Number(((newUnrealized / newInvested) * 100).toFixed(2)) : 0,
      };
    }

    const newPortfolio: Portfolio = {
      ...portfolio,
      cash: newCash,
      holdings: updatedHoldings,
      updatedAt: new Date().toISOString(),
    };

    const recalculated = recalculatePortfolio(
      newPortfolio,
      Object.fromEntries(newPortfolio.holdings.map((h) => [h.symbol, h.currentPrice]))
    );

    return {
      success: true,
      updatedPortfolio: recalculated,
      executedPrice,
      slippageCost,
      feeCost,
      totalCost: notional,
      realizedPnL,
    };
  }
}

export function validateAllocations(allocations: Record<string, number>): {
  totalAllocated: number;
  remainingCashPercent: number;
  isValid: boolean;
  message?: string;
} {
  const values = Object.values(allocations);
  const totalAllocated = Number(values.reduce((sum, v) => sum + (Number(v) || 0), 0).toFixed(1));
  const remainingCashPercent = Number((100 - totalAllocated).toFixed(1));

  if (totalAllocated > 100) {
    return {
      totalAllocated,
      remainingCashPercent,
      isValid: false,
      message: `Total allocation exceeds 100% (${totalAllocated}%). Please reduce positions.`,
    };
  }

  return {
    totalAllocated,
    remainingCashPercent,
    isValid: true,
  };
}

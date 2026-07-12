package cn.pepsiyoung.fund.research.service;

public class FundNotFoundException extends RuntimeException {

  public FundNotFoundException(String fundCode) {
    super("未找到基金：" + fundCode);
  }
}

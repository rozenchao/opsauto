from routine.common.database import EBase, DatabaseFactory
from routine.common.utils.sqlload import LoadIn, LoadOut
from routine.common.logger import logger
from routine.conf.settings import EXCEL_BUILD_PATH, EXCEL_TEMPLATE_PATH
import os


class TranErrorChk:
    """自动化稽核平台稽核点转兑异常数据处理
    """
    def __init__(self, day_id: int) -> None:
        self.day_id = day_id
        self.base = EBase.HWBILLING_KAFKAACT
        self.template = os.path.join(EXCEL_TEMPLATE_PATH, "转兑活动异常数据打标.xlsx")
        self.path = os.path.join(EXCEL_BUILD_PATH, str(self.day_id))
        self.db = DatabaseFactory.create_connect(self.base)
        
    def data_indb(self, filename: str):
        """异常数据入库
        """
        params = {
            'filename': os.path.join(EXCEL_BUILD_PATH, filename),
            'tablename': 'tf_l_discnt_action_chk',
            'base': EBase.HWBILLING_KAFKAACT,
            'columns': 'action_event_id,acct_id,user_id,action_code,discnt_name,money,left_money,start_date_act,end_date_act,start_date_crm,end_date_crm,outer_trade_id,serial_number,product_id,product_name,net_type_code,discount_code,feepolicy_ins_id,prov_code,eparchy_code'
        }
        cnt = LoadIn.in_by_excel(**params)
        logger.info(f"转兑活动异常稽核数据导入{cnt}条")

        sql = f"update hwbilling.tf_l_discnt_action_chk a set a.system = '新架构' where a.DAY_ID = {self.day_id} and a.system is null"
        self.db.execute(sql)
        
    
    def data_chk(self):
        """异常数据打标
        """
        # 将营业打标结果同步到账管
        sql = f"""
        update tf_l_discnt_action_chk a
           set a.crm_remark =
               (select b.remark
                  from WORK_WK.SGY_DISCNT_ACTION_CHK_220809@UQRY_SEL_TO_KAFKA_CRM5 b
                 where a.action_event_id = b.action_event_id)
         where a.day_id = {self.day_id};
         
        update tf_l_discnt_action_chk a
           set a.act_remark = '数据正常'
         where a.day_id = {self.day_id}
           and a.crm_remark in ('有工单取消','CRM实例数据正常，失效时间与工单订购时间一致')
           and a.act_remark is null
           and exists ( select 1 from i_actwork1.tf_b_discnt_deposit b
                         where a.action_event_id = b.action_event_id
                           and b.cancel_tag in ('1','2') );
                    
        update /*+parallel(5)*/tf_l_discnt_action_chk a
           set a.act_remark = '批量迁转数据'
         where a.day_id = {self.day_id}
           and a.crm_remark in ('CRM实例数据正常，失效时间与工单订购时间一致','CRM侧没有实例数据，失效的数据都没有，无法分析','其它原因失效，未查询到详细原因','属于自然到期，CRM实例数据正常，失效时间与工单订购时间一致')
           and a.act_remark is null
           and ( exists ( select 1 from ucr_act5.tf_b_discnt_deposit b
                           where a.action_event_id = b.action_event_id
                             and b.action_rule_id = 99700200 )
                or exists ( select 1 from i_actwork1.tf_b_discnt_deposit b
                             where a.action_event_id = b.action_event_id
                               and b.action_rule_id = 99700200 ) );

        update /*+parallel(5)*/tf_l_discnt_action_chk a
           set a.act_remark = '前台账本变更'
         where a.DAY_ID = {self.day_id}
           and a.act_remark is null
           and a.crm_remark in ('CRM实例数据正常，失效时间与工单订购时间一致','CRM侧没有实例数据，失效的数据都没有，无法分析','其它原因失效，未查询到详细原因','属于自然到期，CRM实例数据正常，失效时间与工单订购时间一致')
           and exists ( select 1
                          from i_actwork1.tf_b_discnt_deposit b,
                               d_acts.tf_b_accountdeposit_change c
                         where a.action_event_id = b.action_event_id
                           and b.acct_id = c.acct_id
                           and b.acct_balance_id = c.acct_balance_id );

        update /*+parallel(10)*/tf_l_discnt_action_chk a
           set a.act_remark = '前台账本变更'
         where a.DAY_ID = {self.day_id}
           and a.act_remark is null
           and a.crm_remark in ('CRM实例数据正常，失效时间与工单订购时间一致','CRM侧没有实例数据，失效的数据都没有，无法分析','其它原因失效，未查询到详细原因','属于自然到期，CRM实例数据正常，失效时间与工单订购时间一致')
           and exists ( select 1
                          from ucr_act5.tf_b_discnt_deposit b,
                               d_acts.tf_b_accountdeposit_change c
                         where a.action_event_id = b.action_event_id
                           and b.acct_id = c.acct_id
                           and b.acct_balance_id = c.acct_balance_id );   

        update /*+parallel(10)*/tf_l_discnt_action_chk a
           set a.act_remark = '前台账本变更'
         where a.DAY_ID = {self.day_id}
           and a.act_remark is null
           and a.crm_remark in ('CRM实例数据正常，失效时间与工单订购时间一致','CRM侧没有实例数据，失效的数据都没有，无法分析','其它原因失效，未查询到详细原因','属于自然到期，CRM实例数据正常，失效时间与工单订购时间一致')
           and exists ( select 1
                          from i_actwork1.tf_b_discnt_deposit b,
                               ucr_act5.tf_b_accountdeposit_change c
                         where a.action_event_id = b.action_event_id
                           and b.acct_id = c.acct_id
                           and b.acct_balance_id = c.acct_balance_id );
                  
        update tf_l_discnt_action_chk a
           set a.act_remark = '营业受理工单竣工延迟'
         where a.day_id = {self.day_id}
           and a.crm_remark in ('CRM实例数据正常，失效时间与工单订购时间一致','CRM侧没有实例数据，失效的数据都没有，无法分析','其它原因失效，未查询到详细原因','属于自然到期，CRM实例数据正常，失效时间与工单订购时间一致')
           and a.act_remark is null
           and exists ( select 1 from ucr_crm5.tf_bh_trade@uqry_sel_to_kafka_crm5 b
                         where a.user_id = b.user_id
                           and a.outer_trade_id = b.trade_id
                           and trunc(b.accept_date,'mm') <> trunc(b.finish_date,'mm') );
        
        update tf_l_discnt_action_chk a
           set a.act_remark = '营业受理工单竣工延迟'
         where a.day_id = {self.day_id}
           and a.crm_remark in ('CRM实例数据正常，失效时间与工单订购时间一致','CRM侧没有实例数据，失效的数据都没有，无法分析','其它原因失效，未查询到详细原因','属于自然到期，CRM实例数据正常，失效时间与工单订购时间一致')
           and a.act_remark is null
           and exists ( select 1 from d_order.tf_bh_trade@uqry_sel_to_kafka_crm5 b
                         where a.user_id = b.user_id
                           and a.outer_trade_id = b.trade_id
                           and trunc(b.accept_date,'mm') <> trunc(b.finish_date,'mm') ); 
        
        update tf_l_discnt_action_chk a
           set a.act_remark = '账管预存工单竣工延迟'
         where a.day_id = {self.day_id}
           and a.crm_remark in ('CRM实例数据正常，失效时间与工单订购时间一致','CRM侧没有实例数据，失效的数据都没有，无法分析','其它原因失效，未查询到详细原因','属于自然到期，CRM实例数据正常，失效时间与工单订购时间一致')
           and a.act_remark is null
           and exists ( select 1 from ucr_act5.tf_b_paylog_chk b
                         where a.user_id = b.user_id
                           and a.outer_trade_id = b.outer_trade_id
                           and trunc(b.trade_time,'mm') <> trunc(b.deal_time,'mm') );

        update tf_l_discnt_action_chk a
           set a.act_remark = '账管预存工单竣工延迟'
         where a.day_id = {self.day_id}
           and a.crm_remark in ('CRM实例数据正常，失效时间与工单订购时间一致','CRM侧没有实例数据，失效的数据都没有，无法分析','其它原因失效，未查询到详细原因','属于自然到期，CRM实例数据正常，失效时间与工单订购时间一致')
           and a.act_remark is null
           and exists ( select 1 from i_actwork1.tf_b_paylog_chk b
                         where a.user_id = b.user_id
                           and a.outer_trade_id = b.outer_trade_id
                           and trunc(b.trade_time,'mm') <> trunc(b.deal_time,'mm') );
        
        update tf_l_discnt_action_chk a
           set a.act_remark = '营业侧无资料，账管无法核实处理'
         where a.day_id = {self.day_id}
           and a.feepolicy_ins_id is null
           and a.act_remark is null;    

        update tf_l_discnt_action_chk a
           set a.act_remark = '非河南用户，无法核实'
         where a.day_id = {self.day_id}
           and a.user_id not like '76%'
           and a.act_remark is null; 

        update tf_l_discnt_action_chk a
           set a.act_remark = '营业实例与活动实例对应错误，非异常数据'
         where a.day_id = {self.day_id}
           and a.feepolicy_ins_id <> a.discount_code;
        
        update from tf_l_discnt_action_chk a
           set a.act_remark = '需要处理'
         where a.day_id = {self.day_id}
           and a.crm_remark not in ('CRM实例数据正常，失效时间与工单订购时间一致','CRM侧没有实例数据，失效的数据都没有，无法分析','其它原因失效，未查询到详细原因','属于自然到期，CRM实例数据正常，失效时间与工单订购时间一致')
           and a.act_remark is null;
        """
        self.db.execute_series(sql)
    
    def web_mark(self):
        """页面打标
        """
        if not os.path.exists(self.path):
            os.mkdir(self.path)

        sql = f"""
        select act_remark, count(1) cnt
          from hwbilling.tf_l_discnt_action_chk a
         where a.DAY_ID = {self.day_id}
         group by act_remark
         order by act_remark
        """
        type_list = self.db.select(sql, dict_form=True)

        for type_info in type_list:
            type_name = type_info["act_remark"]
            # 已处理数据
            sql = f"""
            select to_char(a.action_event_id) as "action_event_id",
                    to_char(a.user_id) as "user_id",
                    a.action_code
            from hwbilling.tf_l_discnt_action_chk a
            where a.DAY_ID = {self.day_id}
            and a.act_remark = '{type_name}'
            """
            
            params = {
                "filename": os.path.join(self.path, f"{type_name}.xlsx"),
                "sql": sql,
                "base": self.base,
                "template": self.template,
                "cell": "A2",                  
            }
            out_cnt = LoadOut.out_by_excel(**params)
            logger.info(f"{type_name!r}数据导出{out_cnt}条。")

        logger.info(f"打标文件导出完毕，路径：{self.path}")
        # 自动打开文件夹
        os.startfile(self.path)


if __name__ == '__main__':
    tranErrorChk = TranErrorChk(20230926)
    # tranErrorChk.data_indb("转兑活动异常稽核-新架构.xlsx")
    # tranErrorChk.data_chk()
    tranErrorChk.web_mark()
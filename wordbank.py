# -*- coding: utf-8 -*-
"""内置词库

每条记录：单词 / 音标 / 中文释义 / 例句 / 难度 / 分类
难度：1 简单、2 困难、3 终极
分类：general 通用、computer 计算机、accounting 会计、business 商务、
      medical 医学、law 法律
"""

LEVELS = [(1, "简单"), (2, "困难"), (3, "终极")]
CATEGORIES = [
    ("general", "通用"),
    ("computer", "计算机"),
    ("accounting", "会计"),
    ("business", "商务"),
    ("medical", "医学"),
    ("law", "法律"),
]
CATEGORY_NAME = dict(CATEGORIES)
LEVEL_NAME = dict(LEVELS)


def _mk(rows, level, cats):
    return [
        {"w": w, "ipa": ipa, "cn": cn, "ex": ex, "lv": level, "cats": tuple(cats)}
        for (w, ipa, cn, ex) in rows
    ]


# ------------------------------------------------------------------ 简单
GENERAL_EASY = _mk([
    ("ability", "/əˈbɪləti/", "n. 能力", "She has the ability to learn fast."),
    ("access", "/ˈækses/", "n. 通道；使用权", "We need access to the files."),
    ("accurate", "/ˈækjərət/", "adj. 准确的", "The data is accurate and fresh."),
    ("achieve", "/əˈtʃiːv/", "v. 实现；达到", "You can achieve the goal today."),
    ("adjust", "/əˈdʒʌst/", "v. 调整", "Adjust the window size as you like."),
    ("admire", "/ədˈmaɪər/", "v. 钦佩", "I admire her patience."),
    ("ancient", "/ˈeɪnʃənt/", "adj. 古代的", "They found an ancient coin."),
    ("appreciate", "/əˈpriːʃieɪt/", "v. 欣赏；感激", "I appreciate your help."),
    ("approach", "/əˈproʊtʃ/", "n. 方法 v. 接近", "Try a different approach."),
    ("argue", "/ˈɑːrɡjuː/", "v. 争论", "They argue about small things."),
    ("attach", "/əˈtætʃ/", "v. 附上；系上", "Attach the file to the email."),
    ("attempt", "/əˈtempt/", "v. 尝试", "He made one more attempt."),
    ("attitude", "/ˈætɪtuːd/", "n. 态度", "A calm attitude helps a lot."),
    ("attract", "/əˈtrækt/", "v. 吸引", "The story attracts many readers."),
    ("available", "/əˈveɪləbl/", "adj. 可获得的", "No seats are available now."),
    ("aware", "/əˈwer/", "adj. 意识到的", "I am aware of the risk."),
    ("balance", "/ˈbæləns/", "n. 平衡", "Keep a balance between work and rest."),
    ("benefit", "/ˈbenɪfɪt/", "n. 益处", "Reading brings long-term benefits."),
    ("brief", "/briːf/", "adj. 简短的", "Keep the note brief."),
    ("budget", "/ˈbʌdʒɪt/", "n. 预算", "The budget is quite tight."),
    ("compare", "/kəmˈper/", "v. 比较", "Compare the two versions."),
    ("compete", "/kəmˈpiːt/", "v. 竞争", "Many teams compete each year."),
    ("consider", "/kənˈsɪdər/", "v. 考虑", "Consider the cost first."),
    ("contain", "/kənˈteɪn/", "v. 包含", "The box contains tools."),
    ("context", "/ˈkɑːntekst/", "n. 上下文；语境", "Read the word in context."),
    ("curious", "/ˈkjʊriəs/", "adj. 好奇的", "Stay curious about words."),
    ("define", "/dɪˈfaɪn/", "v. 定义", "Define the goal in one line."),
    ("depend", "/dɪˈpend/", "v. 依靠", "It depends on the weather."),
    ("develop", "/dɪˈveləp/", "v. 发展；开发", "They develop new firmware."),
    ("device", "/dɪˈvaɪs/", "n. 设备", "The device runs all day."),
    ("element", "/ˈelɪmənt/", "n. 元素；要素", "Trust is a key element."),
    ("environment", "/ɪnˈvaɪrənmənt/", "n. 环境", "A quiet environment helps."),
    ("estimate", "/ˈestɪmeɪt/", "v. 估计", "I estimate ten more minutes."),
    ("evidence", "/ˈevɪdəns/", "n. 证据", "There is no evidence yet."),
    ("exchange", "/ɪksˈtʃeɪndʒ/", "v. 交换", "We exchanged phone numbers."),
    ("expand", "/ɪkˈspænd/", "v. 扩展", "The plan expanded quickly."),
    ("explore", "/ɪkˈsplɔːr/", "v. 探索", "Let's explore the options."),
    ("feature", "/ˈfiːtʃər/", "n. 特征；功能", "This feature saves effort."),
    ("focus", "/ˈfoʊkəs/", "v. 专注", "Focus on one word at a time."),
    ("guarantee", "/ˌɡærənˈtiː/", "v. 保证", "I can't guarantee the result."),
    ("identify", "/aɪˈdentɪfaɪ/", "v. 识别", "Identify the weak points."),
    ("ignore", "/ɪɡˈnɔːr/", "v. 忽略", "Ignore the noise outside."),
    ("impact", "/ˈɪmpækt/", "n. 影响", "Small habits have big impact."),
    ("individual", "/ˌɪndɪˈvɪdʒuəl/", "n. 个人 adj. 个别的", "Each individual learns differently."),
    ("influence", "/ˈɪnfluəns/", "n. 影响", "Music has a strong influence."),
    ("maintain", "/meɪnˈteɪn/", "v. 维持；保养", "Maintain a steady pace."),
    ("mental", "/ˈmentl/", "adj. 心理的", "Mental rest matters too."),
    ("monitor", "/ˈmɑːnɪtər/", "v. 监控", "Monitor the battery level."),
    ("motivate", "/ˈmoʊtɪveɪt/", "v. 激励", "Small wins motivate me."),
    ("obvious", "/ˈɑːbviəs/", "adj. 明显的", "The mistake was obvious."),
    ("occur", "/əˈkɜːr/", "v. 发生", "The error occurs at boot."),
    ("opportunity", "/ˌɑːpərˈtuːnəti/", "n. 机会", "Take the opportunity to speak."),
    ("organize", "/ˈɔːrɡənaɪz/", "v. 组织", "Organize the words by theme."),
    ("origin", "/ˈɔːrɪdʒɪn/", "n. 起源", "The origin is unknown."),
    ("outcome", "/ˈaʊtkʌm/", "n. 结果", "The outcome was positive."),
    ("perform", "/pərˈfɔːrm/", "v. 表现；执行", "The board performs well."),
    ("potential", "/pəˈtenʃl/", "n. 潜力 adj. 潜在的", "The idea has potential."),
    ("practical", "/ˈpræktɪkl/", "adj. 实用的", "Give a practical example."),
    ("predict", "/prɪˈdɪkt/", "v. 预测", "None of us can predict it."),
    ("previous", "/ˈpriːviəs/", "adj. 先前的", "Check the previous entry."),
    ("process", "/ˈprɑːses/", "n. 过程", "The process takes a week."),
    ("provide", "/prəˈvaɪd/", "v. 提供", "The site provides free data."),
    ("purchase", "/ˈpɜːrtʃəs/", "v. 购买", "They purchased two boards."),
    ("reduce", "/rɪˈduːs/", "v. 减少", "Reduce the window size a little."),
    ("require", "/rɪˈkwaɪər/", "v. 需要", "This job requires patience."),
    ("respond", "/rɪˈspɑːnd/", "v. 回应", "Please respond by Friday."),
    ("specific", "/spəˈsɪfɪk/", "adj. 具体的", "Give me a specific example."),
    ("structure", "/ˈstrʌktʃər/", "n. 结构", "The structure is simple."),
    ("suggest", "/səˈdʒest/", "v. 建议", "I suggest a short break."),
    ("summary", "/ˈsʌməri/", "n. 摘要", "Write a short summary."),
    ("transfer", "/trænsˈfɜːr/", "v. 转移", "Transfer the file first."),
    ("trend", "/trend/", "n. 趋势", "The trend is upward."),
    ("unique", "/juˈniːk/", "adj. 独特的", "Every word has a unique feel."),
    ("vital", "/ˈvaɪtl/", "adj. 至关重要的", "Sleep is vital for memory."),
], 1, ["general"])

# ------------------------------------------------------------------ 困难
GENERAL_HARD = _mk([
    ("abandon", "/əˈbændən/", "v. 放弃；抛弃", "They had to abandon the old plan."),
    ("absorb", "/əbˈzɔːrb/", "v. 吸收；专注", "Plants absorb water through roots."),
    ("abstract", "/ˈæbstrækt/", "adj. 抽象的", "This is a rather abstract idea."),
    ("academic", "/ˌækəˈdemɪk/", "adj. 学术的", "He writes for an academic journal."),
    ("acquire", "/əˈkwaɪər/", "v. 获得；习得", "Children acquire language quickly."),
    ("adapt", "/əˈdæpt/", "v. 适应", "The team adapted to the change."),
    ("appropriate", "/əˈproʊpriət/", "adj. 恰当的", "Wear appropriate clothes."),
    ("assume", "/əˈsuːm/", "v. 假定", "Don't assume too much."),
    ("authority", "/əˈθɔːrəti/", "n. 权威；当局", "She speaks with authority."),
    ("barrier", "/ˈbæriər/", "n. 障碍", "Cost is still a barrier."),
    ("bias", "/ˈbaɪəs/", "n. 偏见", "Good data can reduce bias."),
    ("candidate", "/ˈkændɪdeɪt/", "n. 候选人", "She is a strong candidate."),
    ("capable", "/ˈkeɪpəbl/", "adj. 有能力的", "He is capable of finishing it."),
    ("capacity", "/kəˈpæsəti/", "n. 容量；能力", "The battery lost capacity."),
    ("category", "/ˈkætəɡɔːri/", "n. 类别", "Sort them by category."),
    ("challenge", "/ˈtʃælɪndʒ/", "n. 挑战", "This task is a real challenge."),
    ("circumstance", "/ˈsɜːrkəmstæns/", "n. 情况", "Under no circumstance give up."),
    ("collapse", "/kəˈlæps/", "v. 倒塌；崩溃", "The old roof collapsed."),
    ("commit", "/kəˈmɪt/", "v. 承诺；投入", "I commit twenty minutes a day."),
    ("concentrate", "/ˈkɑːnsntreɪt/", "v. 集中注意力", "I can't concentrate here."),
    ("conclude", "/kənˈkluːd/", "v. 得出结论", "We concluded it was safe."),
    ("consistent", "/kənˈsɪstənt/", "adj. 一致的", "His results are consistent."),
    ("construct", "/kənˈstrʌkt/", "v. 建造", "They constructed a small bridge."),
    ("consume", "/kənˈsuːm/", "v. 消耗", "The chip consumes little power."),
    ("contribute", "/kənˈtrɪbjuːt/", "v. 贡献", "Everyone can contribute an idea."),
    ("convey", "/kənˈveɪ/", "v. 传达", "Words convey feeling."),
    ("convince", "/kənˈvɪns/", "v. 使信服", "He convinced me to try."),
    ("crucial", "/ˈkruːʃl/", "adj. 关键的", "Timing is crucial here."),
    ("decline", "/dɪˈklaɪn/", "v. 下降；婉拒", "Sales declined last month."),
    ("demonstrate", "/ˈdemənstreɪt/", "v. 演示；证明", "Let me demonstrate the flow."),
    ("deny", "/dɪˈnaɪ/", "v. 否认", "He denied the mistake."),
    ("derive", "/dɪˈraɪv/", "v. 源自", "The word derives from Latin."),
    ("determine", "/dɪˈtɜːrmɪn/", "v. 决定；查明", "Tests determine the cause."),
    ("discipline", "/ˈdɪsəplɪn/", "n. 纪律；学科", "Daily practice needs discipline."),
    ("distinct", "/dɪˈstɪŋkt/", "adj. 不同的；清晰的", "The two sounds are distinct."),
    ("distribute", "/dɪˈstrɪbjuːt/", "v. 分发", "They distribute the cards."),
    ("diverse", "/daɪˈvɜːrs/", "adj. 多样的", "The city is culturally diverse."),
    ("domestic", "/dəˈmestɪk/", "adj. 国内的；家庭的", "Domestic demand is rising."),
    ("dominate", "/ˈdɑːmɪneɪt/", "v. 支配", "Two firms dominate the market."),
    ("efficient", "/ɪˈfɪʃnt/", "adj. 高效的", "This method is more efficient."),
    ("eliminate", "/ɪˈlɪmɪneɪt/", "v. 消除", "We eliminated the noise."),
    ("emerge", "/ɪˈmɜːrdʒ/", "v. 出现", "A new pattern emerged."),
    ("emphasize", "/ˈemfəsaɪz/", "v. 强调", "She emphasized the deadline."),
    ("encounter", "/ɪnˈkaʊntər/", "v. 遇到", "I encountered a small bug."),
    ("ensure", "/ɪnˈʃʊr/", "v. 确保", "Ensure the data is saved."),
    ("establish", "/ɪˈstæblɪʃ/", "v. 建立", "They established a routine."),
    ("evaluate", "/ɪˈvæljueɪt/", "v. 评估", "Evaluate progress each week."),
    ("eventually", "/ɪˈventʃuəli/", "adv. 最终", "He eventually said yes."),
    ("exceed", "/ɪkˈsiːd/", "v. 超过", "Do not exceed the limit."),
    ("exposure", "/ɪkˈspoʊʒər/", "n. 接触；暴露", "Daily exposure to English helps."),
    ("extend", "/ɪkˈstend/", "v. 延伸；延长", "Extend the cable a bit."),
    ("factor", "/ˈfæktər/", "n. 因素", "Time is the main factor."),
    ("flexible", "/ˈfleksəbl/", "adj. 灵活的", "The schedule is flexible."),
    ("fluent", "/ˈfluːənt/", "adj. 流利的", "He is fluent in three languages."),
    ("frequent", "/ˈfriːkwənt/", "adj. 频繁的", "Frequent review works best."),
    ("fundamental", "/ˌfʌndəˈmentl/", "adj. 基本的", "It is a fundamental rule."),
    ("generate", "/ˈdʒenəreɪt/", "v. 产生", "The panel generates power."),
    ("genuine", "/ˈdʒenjuɪn/", "adj. 真正的", "She showed genuine interest."),
    ("hesitate", "/ˈhezɪteɪt/", "v. 犹豫", "Don't hesitate to ask."),
    ("imply", "/ɪmˈplaɪ/", "v. 暗示", "Her tone implied doubt."),
    ("impose", "/ɪmˈpoʊz/", "v. 强加", "Don't impose your taste."),
    ("incentive", "/ɪnˈsentɪv/", "n. 激励", "Progress is a good incentive."),
    ("indicate", "/ˈɪndɪkeɪt/", "v. 表明", "The light indicates power."),
    ("initial", "/ɪˈnɪʃl/", "adj. 最初的", "The initial test passed."),
    ("innovate", "/ˈɪnəveɪt/", "v. 创新", "Small teams can innovate fast."),
    ("insight", "/ˈɪnsaɪt/", "n. 洞察力", "The note gave me insight."),
    ("integrate", "/ˈɪntɪɡreɪt/", "v. 整合", "Integrate the two modules."),
    ("interpret", "/ɪnˈtɜːrprət/", "v. 解释；口译", "How do you interpret this line?"),
    ("investigate", "/ɪnˈvestɪɡeɪt/", "v. 调查", "They investigate the failure."),
    ("involve", "/ɪnˈvɑːlv/", "v. 涉及", "The job involves travel."),
    ("justify", "/ˈdʒʌstɪfaɪ/", "v. 证明正当", "Nothing can justify cheating."),
    ("launch", "/lɔːntʃ/", "v. 推出；发射", "They launch the app today."),
    ("mature", "/məˈtʃʊr/", "adj. 成熟的", "The product is mature now."),
    ("mechanism", "/ˈmekənɪzəm/", "n. 机制", "A simple feedback mechanism."),
    ("modify", "/ˈmɑːdɪfaɪ/", "v. 修改", "Modify the config file."),
    ("notion", "/ˈnoʊʃn/", "n. 观念", "He rejected the old notion."),
    ("objective", "/əbˈdʒektɪv/", "n. 目标 adj. 客观的", "State one clear objective."),
    ("obtain", "/əbˈteɪn/", "v. 获得", "You can obtain a copy online."),
    ("perceive", "/pərˈsiːv/", "v. 察觉", "We perceive time differently."),
    ("perspective", "/pərˈspektɪv/", "n. 视角", "Look from another perspective."),
    ("persuade", "/pərˈsweɪd/", "v. 说服", "He persuaded her to stay."),
    ("precise", "/prɪˈsaɪs/", "adj. 精确的", "We need a precise figure."),
    ("preserve", "/prɪˈzɜːrv/", "v. 保存", "Preserve the original file."),
    ("principle", "/ˈprɪnsəpl/", "n. 原则", "Stick to one principle."),
    ("priority", "/praɪˈɔːrəti/", "n. 优先事项", "Set the priority first."),
    ("proceed", "/proʊˈsiːd/", "v. 继续进行", "Please proceed with the plan."),
    ("prohibit", "/prəˈhɪbɪt/", "v. 禁止", "The rules prohibit smoking."),
    ("promote", "/prəˈmoʊt/", "v. 促进；晋升", "They promote healthy habits."),
    ("propose", "/prəˈpoʊz/", "v. 提议", "I propose a short break."),
    ("pursue", "/pərˈsuː/", "v. 追求", "Pursue what you enjoy."),
    ("reveal", "/rɪˈviːl/", "v. 揭示", "The test revealed one flaw."),
    ("significant", "/sɪɡˈnɪfɪkənt/", "adj. 显著的", "There is a significant gain."),
    ("strategy", "/ˈstrætədʒi/", "n. 策略", "Our strategy is simple."),
    ("sufficient", "/səˈfɪʃnt/", "adj. 充足的", "Two hours is sufficient."),
    ("sustain", "/səˈsteɪn/", "v. 维持", "Can you sustain this pace?"),
    ("thorough", "/ˈθɜːroʊ/", "adj. 彻底的", "She did a thorough check."),
    ("tolerate", "/ˈtɑːləreɪt/", "v. 容忍", "I can't tolerate loud noise."),
    ("transform", "/trænsˈfɔːrm/", "v. 转变", "The update transformed it."),
    ("valid", "/ˈvælɪd/", "adj. 有效的", "The ticket is still valid."),
    ("vary", "/ˈveri/", "v. 变化", "Prices vary by season."),
    ("verify", "/ˈverɪfaɪ/", "v. 核实", "Verify the numbers again."),
    ("volume", "/ˈvɑːljuːm/", "n. 体积；量", "The volume doubled in a year."),
    ("withdraw", "/wɪðˈdrɔː/", "v. 撤回；取款", "He withdrew the offer."),
    ("yield", "/jiːld/", "v. 产生；屈服", "The test yielded new data."),
], 2, ["general"])

# ------------------------------------------------------------------ 终极
GENERAL_ULTIMATE = _mk([
    ("abolish", "/əˈbɑːlɪʃ/", "v. 废除", "They voted to abolish the rule."),
    ("absurd", "/əbˈsɜːrd/", "adj. 荒谬的", "The whole argument is absurd."),
    ("advocate", "/ˈædvəkeɪt/", "v. 提倡", "They advocate a simpler life."),
    ("alleviate", "/əˈliːvieɪt/", "v. 减轻", "The drug alleviates the pain."),
    ("ambiguous", "/æmˈbɪɡjuəs/", "adj. 模棱两可的", "His answer was ambiguous."),
    ("anticipate", "/ænˈtɪsɪpeɪt/", "v. 预料", "We anticipate a quiet week."),
    ("arbitrary", "/ˈɑːrbɪtreri/", "adj. 武断的", "The cut-off seems arbitrary."),
    ("articulate", "/ɑːrˈtɪkjuleɪt/", "v. 清晰表达", "She articulated the idea well."),
    ("ascertain", "/ˌæsərˈteɪn/", "v. 查明", "We must ascertain the cause."),
    ("authentic", "/ɔːˈθentɪk/", "adj. 真实的；正宗的", "This is an authentic copy."),
    ("coherent", "/koʊˈhɪrənt/", "adj. 连贯的", "Give me a coherent answer."),
    ("commodity", "/kəˈmɑːdəti/", "n. 商品", "Time is a scarce commodity."),
    ("compensate", "/ˈkɑːmpenseɪt/", "v. 补偿", "Nothing can compensate for that."),
    ("comprehensive", "/ˌkɑːmprɪˈhensɪv/", "adj. 全面的", "We need a comprehensive review."),
    ("consensus", "/kənˈsensəs/", "n. 共识", "The team reached a consensus."),
    ("constrain", "/kənˈstreɪn/", "v. 限制", "Time constrains the design."),
    ("contradict", "/ˌkɑːntrəˈdɪkt/", "v. 反驳；与…矛盾", "The data contradicts the claim."),
    ("controversy", "/ˈkɑːntrəvɜːrsi/", "n. 争议", "The change caused controversy."),
    ("credible", "/ˈkredəbl/", "adj. 可信的", "That is a credible source."),
    ("deteriorate", "/dɪˈtɪriəreɪt/", "v. 恶化", "The signal deteriorated fast."),
    ("deviate", "/ˈdiːvieɪt/", "v. 偏离", "Do not deviate from the plan."),
    ("diminish", "/dɪˈmɪnɪʃ/", "v. 减少；削弱", "Interest diminished over time."),
    ("discrepancy", "/dɪsˈkrepənsi/", "n. 差异", "There is a small discrepancy."),
    ("elaborate", "/ɪˈlæbərət/", "adj. 精细的", "He gave an elaborate answer."),
    ("empirical", "/ɪmˈpɪrɪkl/", "adj. 实证的；经验的", "We need empirical evidence."),
    ("endorse", "/ɪnˈdɔːrs/", "v. 支持；背书", "She endorsed the proposal."),
    ("entail", "/ɪnˈteɪl/", "v. 牵涉；需要", "The role entails some travel."),
    ("equilibrium", "/ˌiːkwɪˈlɪbriəm/", "n. 平衡", "The system returns to equilibrium."),
    ("erode", "/ɪˈroʊd/", "v. 侵蚀", "Delay erodes trust."),
    ("facilitate", "/fəˈsɪlɪteɪt/", "v. 促进；使便利", "The tool facilitates review."),
    ("feasible", "/ˈfiːzəbl/", "adj. 可行的", "Is the schedule feasible?"),
    ("fluctuate", "/ˈflʌktʃueɪt/", "v. 波动", "Prices fluctuate every week."),
    ("foster", "/ˈfɔːstər/", "v. 培养；促进", "Good habits foster focus."),
    ("hamper", "/ˈhæmpər/", "v. 阻碍", "Noise hampers concentration."),
    ("hierarchy", "/ˈhaɪərɑːrki/", "n. 等级制度", "The hierarchy is quite flat."),
    ("impetus", "/ˈɪmpɪtəs/", "n. 推动力", "The grant gave fresh impetus."),
    ("incur", "/ɪnˈkɜːr/", "v. 招致（损失）", "Late fees incur extra cost."),
    ("indispensable", "/ˌɪndɪˈspensəbl/", "adj. 不可或缺的", "Tests are indispensable here."),
    ("induce", "/ɪnˈduːs/", "v. 诱使；引起", "Nothing could induce him to stay."),
    ("inherent", "/ɪnˈhɪrənt/", "adj. 固有的", "Every method has inherent limits."),
    ("intricate", "/ˈɪntrɪkət/", "adj. 错综复杂的", "The wiring is intricate."),
    ("intrinsic", "/ɪnˈtrɪnzɪk/", "adj. 内在的", "Curiosity has intrinsic value."),
    ("leverage", "/ˈlevərɪdʒ/", "v. 利用 n. 杠杆", "Leverage the existing library."),
    ("mitigate", "/ˈmɪtɪɡeɪt/", "v. 缓解", "Backups mitigate the risk."),
    ("nuance", "/ˈnuːɑːns/", "n. 细微差别", "Every word carries a nuance."),
    ("obsolete", "/ˌɑːbsəˈliːt/", "adj. 过时的", "The driver is now obsolete."),
    ("paradigm", "/ˈpærədaɪm/", "n. 范式", "It marks a paradigm shift."),
    ("plausible", "/ˈplɔːzəbl/", "adj. 貌似合理的", "That sounds plausible."),
    ("pragmatic", "/præɡˈmætɪk/", "adj. 务实的", "Take a pragmatic approach."),
    ("prevalent", "/ˈprevələnt/", "adj. 普遍的", "The habit is prevalent here."),
    ("profound", "/prəˈfaʊnd/", "adj. 深刻的", "The change had a profound effect."),
    ("propensity", "/prəˈpensəti/", "n. 倾向", "He has a propensity to overthink."),
    ("reconcile", "/ˈrekənsaɪl/", "v. 调和；使一致", "Can you reconcile the two views?"),
    ("redundant", "/rɪˈdʌndənt/", "adj. 多余的", "Remove the redundant lines."),
    ("resilient", "/rɪˈzɪliənt/", "adj. 有韧性的", "The system is surprisingly resilient."),
    ("scrutiny", "/ˈskruːtəni/", "n. 细查", "The plan failed under scrutiny."),
    ("speculate", "/ˈspekjuleɪt/", "v. 推测", "We can only speculate now."),
    ("stagnant", "/ˈstæɡnənt/", "adj. 停滞的", "Sales stayed stagnant."),
    ("subtle", "/ˈsʌtl/", "adj. 微妙的", "There is a subtle difference."),
    ("tangible", "/ˈtændʒəbl/", "adj. 有形的；可触摸的", "We saw tangible progress."),
    ("tentative", "/ˈtentətɪv/", "adj. 暂定的", "This is a tentative plan."),
    ("undermine", "/ˌʌndərˈmaɪn/", "v. 削弱", "Constant changes undermine trust."),
    ("unprecedented", "/ʌnˈpresɪdentɪd/", "adj. 空前的", "Growth hit an unprecedented rate."),
    ("viable", "/ˈvaɪəbl/", "adj. 可行的", "Is the option still viable?"),
], 3, ["general"])

# ------------------------------------------------------------------ 计算机
COMPUTER = _mk([
    ("database", "/ˈdeɪtəbeɪs/", "n. 数据库", "The database stores every record."),
    ("debug", "/ˌdiːˈbʌɡ/", "v. 调试", "Let me debug this function."),
    ("interface", "/ˈɪntərfeɪs/", "n. 接口；界面", "The interface is easy to use."),
    ("memory", "/ˈmeməri/", "n. 内存", "The process ran out of memory."),
    ("module", "/ˈmɑːdʒuːl/", "n. 模块", "Split it into a module."),
    ("network", "/ˈnetwɜːrk/", "n. 网络", "The network is down again."),
    ("server", "/ˈsɜːrvər/", "n. 服务器", "The server is busy right now."),
    ("variable", "/ˈveriəbl/", "n. 变量", "Declare the variable first."),
    ("port", "/pɔːrt/", "n. 端口", "The port is already in use."),
    ("backup", "/ˈbækʌp/", "n. 备份", "Keep a nightly backup."),
    ("permission", "/pərˈmɪʃn/", "n. 权限", "You lack write permission."),
    ("binary", "/ˈbaɪnəri/", "adj. 二进制的", "Ship the binary file."),
], 1, ["computer"]) + _mk([
    ("algorithm", "/ˈælɡərɪðəm/", "n. 算法", "This algorithm runs in linear time."),
    ("bandwidth", "/ˈbændwɪdθ/", "n. 带宽", "The bandwidth is not enough."),
    ("buffer", "/ˈbʌfər/", "n. 缓冲区", "Copy the data into a buffer."),
    ("cache", "/kæʃ/", "n. 缓存", "Clear the cache and retry."),
    ("compile", "/kəmˈpaɪl/", "v. 编译", "Compile the code again."),
    ("deployment", "/dɪˈplɔɪmənt/", "n. 部署", "The deployment failed at midnight."),
    ("encrypt", "/ɪnˈkrɪpt/", "v. 加密", "Encrypt the backup file."),
    ("firmware", "/ˈfɜːrmwer/", "n. 固件", "Update the firmware first."),
    ("framework", "/ˈfreɪmwɜːrk/", "n. 框架", "They built a small framework."),
    ("iterate", "/ˈɪtəreɪt/", "v. 迭代；遍历", "Iterate over the list."),
    ("protocol", "/ˈproʊtəkɔːl/", "n. 协议", "The protocol defines the message."),
    ("repository", "/rɪˈpɑːzətɔːri/", "n. 代码仓库", "Push it to the repository."),
    ("runtime", "/ˈrʌntaɪm/", "n. 运行时", "The runtime crashed twice."),
    ("syntax", "/ˈsɪntæks/", "n. 语法", "There is a syntax error."),
    ("thread", "/θred/", "n. 线程", "The thread is blocked."),
    ("virtual", "/ˈvɜːrtʃuəl/", "adj. 虚拟的", "It runs in a virtual machine."),
    ("dependency", "/dɪˈpendənsi/", "n. 依赖", "One dependency is missing."),
    ("endpoint", "/ˈendpɔɪnt/", "n. 端点", "Call the endpoint twice."),
], 2, ["computer"]) + _mk([
    ("concurrency", "/kənˈkɜːrənsi/", "n. 并发", "Concurrency bugs are hard to find."),
    ("kernel", "/ˈkɜːrnl/", "n. 内核", "The kernel handles the interrupt."),
    ("latency", "/ˈleɪtnsi/", "n. 延迟", "Lower latency helps the game."),
    ("recursion", "/rɪˈkɜːrʒn/", "n. 递归", "Recursion needs a base case."),
    ("schema", "/ˈskiːmə/", "n. 模式；结构", "The schema changed again."),
    ("throughput", "/ˈθruːpʊt/", "n. 吞吐量", "Throughput doubled after the fix."),
], 3, ["computer"])

# ------------------------------------------------------------------ 会计
ACCOUNTING = _mk([
    ("expense", "/ɪkˈspens/", "n. 费用", "Record the expense this month."),
    ("invoice", "/ˈɪnvɔɪs/", "n. 发票", "Send the invoice today."),
    ("bookkeeping", "/ˈbʊkkiːpɪŋ/", "n. 记账", "Bookkeeping takes an hour a day."),
    ("cashflow", "/ˈkæʃfloʊ/", "n. 现金流", "Cashflow is tight this quarter."),
], 1, ["accounting"]) + _mk([
    ("asset", "/ˈæset/", "n. 资产", "The asset is listed on the balance sheet."),
    ("liability", "/ˌlaɪəˈbɪləti/", "n. 负债", "Every liability must be recorded."),
    ("equity", "/ˈekwəti/", "n. 所有者权益", "Equity equals assets minus liabilities."),
    ("revenue", "/ˈrevənuː/", "n. 收入", "Revenue grew by ten percent."),
    ("audit", "/ˈɔːdɪt/", "n. 审计", "The audit starts next week."),
    ("ledger", "/ˈledʒər/", "n. 总账", "Post it to the general ledger."),
    ("receivable", "/rɪˈsiːvəbl/", "n. 应收账款", "Accounts receivable rose sharply."),
    ("payable", "/ˈpeɪəbl/", "n. 应付账款", "Accounts payable is due monthly."),
    ("journal", "/ˈdʒɜːrnl/", "n. 日记账", "Write the entry in the journal."),
    ("debit", "/ˈdebɪt/", "n. 借方 v. 记入借方", "Debit the cash account."),
    ("credit", "/ˈkredɪt/", "n. 贷方", "Credit the revenue account."),
    ("capital", "/ˈkæpɪtl/", "n. 资本", "They raised new capital."),
    ("dividend", "/ˈdɪvɪdend/", "n. 股息", "The dividend is paid quarterly."),
    ("inventory", "/ˈɪnvəntɔːri/", "n. 存货", "Inventory is counted every month."),
    ("entity", "/ˈentəti/", "n. 会计主体", "Each entity reports separately."),
    ("fiscal", "/ˈfɪskl/", "adj. 财政的", "The fiscal year ends in March."),
    ("voucher", "/ˈvaʊtʃər/", "n. 凭证", "Attach the voucher to the entry."),
    ("surplus", "/ˈsɜːrpləs/", "n. 盈余", "The account shows a surplus."),
    ("deficit", "/ˈdefɪsɪt/", "n. 赤字", "The deficit widened again."),
    ("margin", "/ˈmɑːrdʒɪn/", "n. 利润率；边际", "Gross margin fell slightly."),
], 2, ["accounting"]) + _mk([
    ("depreciation", "/dɪˌpriːʃiˈeɪʃn/", "n. 折旧", "Depreciation lowers the book value."),
    ("amortization", "/ˌæmərtəˈzeɪʃn/", "n. 摊销", "The loan needs amortization."),
    ("accrual", "/əˈkruːəl/", "n. 权责发生制", "Accrual accounting matches periods."),
    ("liquidity", "/lɪˈkwɪdəti/", "n. 流动性", "The firm has strong liquidity."),
    ("solvency", "/ˈsɑːlvənsi/", "n. 偿付能力", "Analysts checked the solvency."),
    ("reconciliation", "/ˌrekənˌsɪliˈeɪʃn/", "n. 对账", "Bank reconciliation found one error."),
    ("provision", "/prəˈvɪʒn/", "n. 准备金", "They set aside a provision."),
    ("overhead", "/ˈoʊvərhed/", "n. 间接费用", "Overhead eats the profit."),
], 3, ["accounting"])

# ------------------------------------------------------------------ 商务
BUSINESS = _mk([
    ("contract", "/ˈkɑːntrækt/", "n. 合同", "Read the contract before signing."),
    ("proposal", "/prəˈpoʊzl/", "n. 提案", "They accepted our proposal."),
    ("supplier", "/səˈplaɪər/", "n. 供应商", "Find a second supplier."),
    ("retail", "/ˈriːteɪl/", "n. 零售", "Retail sales rose in spring."),
    ("brand", "/brænd/", "n. 品牌", "The brand is well known."),
    ("consumer", "/kənˈsuːmər/", "n. 消费者", "Consumers prefer simpler apps."),
    ("demand", "/dɪˈmænd/", "n. 需求", "Demand exceeded supply."),
    ("supply", "/səˈplaɪ/", "n. 供给", "Supply is still limited."),
], 1, ["business"]) + _mk([
    ("negotiate", "/nɪˈɡoʊʃieɪt/", "v. 谈判", "They negotiated a better price."),
    ("stakeholder", "/ˈsteɪkhoʊldər/", "n. 利益相关者", "Every stakeholder got a copy."),
    ("quotation", "/kwoʊˈteɪʃn/", "n. 报价", "Send us a quotation first."),
    ("logistics", "/ləˈdʒɪstɪks/", "n. 物流", "Logistics costs went up."),
    ("wholesale", "/ˈhoʊlseɪl/", "n. 批发", "They sell wholesale only."),
    ("campaign", "/kæmˈpeɪn/", "n. 营销活动", "The campaign starts Monday."),
    ("merger", "/ˈmɜːrdʒər/", "n. （公司）合并", "The merger took a year."),
    ("venture", "/ˈventʃər/", "n. 风险投资；创业", "The venture failed quickly."),
    ("benchmark", "/ˈbentʃmɑːrk/", "n. 基准", "Set a benchmark for speed."),
    ("quota", "/ˈkwoʊtə/", "n. 配额", "We met the monthly quota."),
    ("rebate", "/ˈriːbeɪt/", "n. 返款；折扣", "The rebate arrives in June."),
    ("turnover", "/ˈtɜːrnoʊvər/", "n. 营业额；人员流动", "Turnover improved slightly."),
    ("shareholder", "/ˈʃerhoʊldər/", "n. 股东", "Shareholders approved the plan."),
    ("outsourcing", "/ˈaʊtsɔːrsɪŋ/", "n. 外包", "Outsourcing cut the cost."),
], 2, ["business"]) + _mk([
    ("acquisition", "/ˌækwɪˈzɪʃn/", "n. 收购", "The acquisition closed in May."),
    ("entrepreneur", "/ˌɑːntrəprəˈnɜːr/", "n. 创业者", "The entrepreneur raised funds."),
    ("franchise", "/ˈfræntʃaɪz/", "n. 特许经营", "They bought a coffee franchise."),
    ("procurement", "/prəˈkjʊrmənt/", "n. 采购", "Procurement takes two weeks."),
], 3, ["business"])

# ------------------------------------------------------------------ 医学
MEDICAL = _mk([
    ("symptom", "/ˈsɪmptəm/", "n. 症状", "Fever is the first symptom."),
    ("infection", "/ɪnˈfekʃn/", "n. 感染", "The infection cleared in a week."),
    ("surgery", "/ˈsɜːrdʒəri/", "n. 手术", "The surgery went smoothly."),
    ("wound", "/wuːnd/", "n. 伤口", "Clean the wound twice a day."),
    ("allergy", "/ˈælərdʒi/", "n. 过敏", "He has a food allergy."),
], 1, ["medical"]) + _mk([
    ("diagnosis", "/ˌdaɪəɡˈnoʊsɪs/", "n. 诊断", "The diagnosis took three days."),
    ("therapy", "/ˈθerəpi/", "n. 治疗", "The therapy lasted six weeks."),
    ("vaccine", "/vækˈsiːn/", "n. 疫苗", "The vaccine is free of charge."),
    ("chronic", "/ˈkrɑːnɪk/", "adj. 慢性的", "He has a chronic cough."),
    ("prescription", "/prɪˈskrɪpʃn/", "n. 处方", "Bring the prescription with you."),
    ("dosage", "/ˈdoʊsɪdʒ/", "n. 剂量", "Do not exceed the dosage."),
    ("antibiotic", "/ˌæntibaɪˈɑːtɪk/", "n. 抗生素", "Antibiotics need a prescription."),
    ("physician", "/fɪˈzɪʃn/", "n. 内科医生", "Ask your physician first."),
    ("clinical", "/ˈklɪnɪkl/", "adj. 临床的", "The clinical trial is ongoing."),
    ("epidemic", "/ˌepɪˈdemɪk/", "n. 流行病", "The epidemic spread fast."),
    ("tissue", "/ˈtɪʃuː/", "n. 组织", "The tissue healed slowly."),
], 2, ["medical"]) + _mk([
    ("immunity", "/ɪˈmjuːnəti/", "n. 免疫力", "Sleep supports immunity."),
    ("inflammation", "/ˌɪnfləˈmeɪʃn/", "n. 炎症", "The scan shows inflammation."),
    ("acute", "/əˈkjuːt/", "adj. 急性的", "He felt acute pain."),
    ("anesthesia", "/ˌænəsˈθiːʒə/", "n. 麻醉", "The anesthesia wore off early."),
    ("pathology", "/pəˈθɑːlədʒi/", "n. 病理学", "Pathology confirmed the result."),
    ("prognosis", "/prɑːɡˈnoʊsɪs/", "n. 预后", "The prognosis is encouraging."),
    ("rehabilitation", "/ˌriːhəˌbɪlɪˈteɪʃn/", "n. 康复", "Rehabilitation takes patience."),
    ("metabolism", "/məˈtæbəlɪzəm/", "n. 新陈代谢", "Exercise speeds up metabolism."),
], 3, ["medical"])

# ------------------------------------------------------------------ 法律
LAW = _mk([
    ("lawsuit", "/ˈlɔːsuːt/", "n. 诉讼", "They filed a lawsuit last week."),
    ("patent", "/ˈpætnt/", "n. 专利", "The patent expires in ten years."),
    ("copyright", "/ˈkɑːpiraɪt/", "n. 版权", "The copyright belongs to the author."),
    ("witness", "/ˈwɪtnəs/", "n. 证人", "The witness spoke clearly."),
], 1, ["law"]) + _mk([
    ("clause", "/klɔːz/", "n. 条款", "Read clause four carefully."),
    ("verdict", "/ˈvɜːrdɪkt/", "n. 裁决", "The verdict came after lunch."),
    ("defendant", "/dɪˈfendənt/", "n. 被告", "The defendant said nothing."),
    ("testimony", "/ˈtestɪmoʊni/", "n. 证词", "Her testimony was consistent."),
    ("custody", "/ˈkʌstədi/", "n. 监护权；羁押", "They share custody of the child."),
    ("breach", "/briːtʃ/", "n. 违约；违反", "That is a breach of contract."),
    ("damages", "/ˈdæmɪdʒɪz/", "n. 损害赔偿金", "The court awarded damages."),
    ("liable", "/ˈlaɪəbl/", "adj. 负有责任的", "The firm is liable for the loss."),
    ("appeal", "/əˈpiːl/", "n. 上诉 v. 上诉", "They filed an appeal."),
    ("compliance", "/kəmˈplaɪəns/", "n. 合规", "Compliance training is required."),
], 2, ["law"]) + _mk([
    ("statute", "/ˈstætʃuːt/", "n. 成文法", "The statute was amended last year."),
    ("plaintiff", "/ˈpleɪntɪf/", "n. 原告", "The plaintiff presented new evidence."),
    ("litigation", "/ˌlɪtɪˈɡeɪʃn/", "n. 诉讼程序", "Litigation may take years."),
    ("jurisdiction", "/ˌdʒʊrɪsˈdɪkʃn/", "n. 管辖权", "The case is outside our jurisdiction."),
    ("allegation", "/ˌæləˈɡeɪʃn/", "n. 指控", "The allegation was never proven."),
    ("negligence", "/ˈneɡlɪdʒəns/", "n. 过失", "The claim is based on negligence."),
    ("arbitration", "/ˌɑːrbɪˈtreɪʃn/", "n. 仲裁", "The dispute went to arbitration."),
    ("prosecute", "/ˈprɑːsɪkjuːt/", "v. 起诉；检控", "They decided to prosecute."),
], 3, ["law"])



# ------------------------------------------------- 专业分类的入门 / 高阶补充
EXTRA = (
    _mk([
        ("account", "/əˈkaʊnt/", "n. 账户", "Open a new account today."),
        ("receipt", "/rɪˈsiːt/", "n. 收据", "Keep the receipt for the refund."),
        ("payment", "/ˈpeɪmənt/", "n. 付款", "The payment arrived on Monday."),
        ("salary", "/ˈsæləri/", "n. 薪水", "Her salary is paid monthly."),
        ("tax", "/tæks/", "n. 税", "The tax is due next month."),
        ("cost", "/kɔːst/", "n. 成本", "The cost is too high."),
    ], 1, ["accounting"]) +
    _mk([
        ("file", "/faɪl/", "n. 文件", "Save the file before closing."),
        ("code", "/koʊd/", "n. 代码", "The code is easy to read."),
        ("program", "/ˈproʊɡræm/", "n. 程序", "The program starts at boot."),
        ("data", "/ˈdeɪtə/", "n. 数据", "Back up the data first."),
        ("user", "/ˈjuːzər/", "n. 用户", "The user reported a bug."),
        ("disk", "/dɪsk/", "n. 磁盘", "The disk is almost full."),
    ], 1, ["computer"]) +
    _mk([
        ("price", "/praɪs/", "n. 价格", "The price went up again."),
        ("order", "/ˈɔːrdər/", "n. 订单", "The order ships tomorrow."),
        ("customer", "/ˈkʌstəmər/", "n. 客户", "The customer asked for a refund."),
        ("manager", "/ˈmænɪdʒər/", "n. 经理", "The manager approved it."),
        ("market", "/ˈmɑːrkɪt/", "n. 市场", "The market is growing fast."),
        ("profit", "/ˈprɑːfɪt/", "n. 利润", "Profit rose in the third quarter."),
    ], 1, ["business"]) +
    _mk([
        ("patient", "/ˈpeɪʃnt/", "n. 病人", "The patient is resting now."),
        ("medicine", "/ˈmedɪsn/", "n. 药物", "Take the medicine after dinner."),
        ("health", "/helθ/", "n. 健康", "Health comes before work."),
        ("blood", "/blʌd/", "n. 血液", "They took a blood sample."),
        ("fever", "/ˈfiːvər/", "n. 发烧", "The fever lasted two days."),
        ("pain", "/peɪn/", "n. 疼痛", "The pain is nearly gone."),
    ], 1, ["medical"]) +
    _mk([
        ("law", "/lɔː/", "n. 法律", "The new law starts in May."),
        ("court", "/kɔːrt/", "n. 法庭", "The court opens at nine."),
        ("judge", "/dʒʌdʒ/", "n. 法官", "The judge asked for silence."),
        ("lawyer", "/ˈlɔːjər/", "n. 律师", "Her lawyer reviewed the file."),
        ("crime", "/kraɪm/", "n. 犯罪", "The crime rate fell."),
        ("fine", "/faɪn/", "n. 罚款", "He paid a small fine."),
    ], 1, ["law"]) +
    _mk([
        ("monopoly", "/məˈnɑːpəli/", "n. 垄断", "The firm holds a monopoly."),
        ("valuation", "/ˌvæljuˈeɪʃn/", "n. 估值", "The valuation looks generous."),
        ("conglomerate", "/kənˈɡlɑːmərət/", "n. 企业集团", "It is a global conglomerate."),
        ("synergy", "/ˈsɪnərdʒi/", "n. 协同效应", "The deal promises synergy."),
    ], 3, ["business"])
)


# --------------------------------------------------- 第二批扩充（常用 + 进阶 + 专业）
EXTRA2 = (
    _mk([
        ("accept", "/əkˈsept/", "v. 接受", "She accepted the offer."),
        ("afford", "/əˈfɔːrd/", "v. 负担得起", "We can't afford a new car."),
        ("answer", "/ˈænsər/", "n. 答案 v. 回答", "Nobody knew the answer."),
        ("arrive", "/əˈraɪv/", "v. 到达", "The train arrived on time."),
        ("borrow", "/ˈbɑːroʊ/", "v. 借入", "Can I borrow your pen?"),
        ("breathe", "/briːð/", "v. 呼吸", "Breathe slowly and relax."),
        ("choose", "/tʃuːz/", "v. 选择", "Choose one word a day."),
        ("collect", "/kəˈlekt/", "v. 收集", "She collects old coins."),
        ("comfort", "/ˈkʌmfərt/", "n. 舒适", "This chair gives comfort."),
        ("decide", "/dɪˈsaɪd/", "v. 决定", "We decided to stay."),
        ("describe", "/dɪˈskraɪb/", "v. 描述", "Describe the picture."),
        ("discover", "/dɪˈskʌvər/", "v. 发现", "They discovered a new path."),
        ("enjoy", "/ɪnˈdʒɔɪ/", "v. 享受", "I enjoy reading at night."),
        ("explain", "/ɪkˈspleɪn/", "v. 解释", "Explain it in one line."),
        ("forget", "/fərˈɡet/", "v. 忘记", "Don't forget the password."),
        ("imagine", "/ɪˈmædʒɪn/", "v. 想象", "Imagine a quiet room."),
        ("improve", "/ɪmˈpruːv/", "v. 改进", "Practice improves speed."),
        ("invite", "/ɪnˈvaɪt/", "v. 邀请", "They invited us to dinner."),
        ("learn", "/lɜːrn/", "v. 学习", "Children learn by playing."),
        ("notice", "/ˈnoʊtɪs/", "v. 注意到", "I noticed a small change."),
        ("prepare", "/prɪˈper/", "v. 准备", "Prepare the data first."),
        ("receive", "/rɪˈsiːv/", "v. 收到", "I received your message."),
        ("remember", "/rɪˈmembər/", "v. 记得", "Remember to save the file."),
        ("share", "/ʃer/", "v. 分享", "Share the link with me."),
        ("travel", "/ˈtrævl/", "v. 旅行", "They travel every summer."),
    ], 1, ["general"]) +
    _mk([
        ("accompany", "/əˈkʌmpəni/", "v. 陪伴", "She accompanied him to the door."),
        ("accumulate", "/əˈkjuːmjəleɪt/", "v. 积累", "Small gains accumulate fast."),
        ("adequate", "/ˈædɪkwət/", "adj. 足够的", "The room is adequate for four."),
        ("assign", "/əˈsaɪn/", "v. 分配", "They assigned the task to me."),
        ("boost", "/buːst/", "v. 提升", "The update boosted speed."),
        ("cautious", "/ˈkɔːʃəs/", "adj. 谨慎的", "Be cautious with big changes."),
        ("chief", "/tʃiːf/", "adj. 主要的", "The chief risk is time."),
        ("combat", "/ˈkɑːmbæt/", "v. 对抗", "Exercise helps combat stress."),
        ("combine", "/kəmˈbaɪn/", "v. 结合", "Combine the two lists."),
        ("comment", "/ˈkɑːment/", "n. 评论", "Add a short comment."),
        ("consult", "/kənˈsʌlt/", "v. 咨询；查阅", "Consult the manual first."),
        ("convert", "/kənˈvɜːrt/", "v. 转换", "Convert the file to PDF."),
        ("decrease", "/dɪˈkriːs/", "v. 减少", "Costs decreased this year."),
        ("deliver", "/dɪˈlɪvər/", "v. 交付", "We deliver every Friday."),
        ("depart", "/dɪˈpɑːrt/", "v. 出发", "The train departs at six."),
        ("deserve", "/dɪˈzɜːrv/", "v. 值得", "You deserve a break."),
        ("eager", "/ˈiːɡər/", "adj. 渴望的", "She is eager to start."),
        ("engage", "/ɪnˈɡeɪdʒ/", "v. 参与；吸引", "The talk engaged everyone."),
        ("forecast", "/ˈfɔːrkæst/", "n. 预测", "The forecast looks good."),
        ("gain", "/ɡeɪn/", "v. 获得", "He gained useful skills."),
        ("handle", "/ˈhændl/", "v. 处理", "I can handle this case."),
        ("highlight", "/ˈhaɪlaɪt/", "v. 突出", "Highlight the key point."),
        ("insist", "/ɪnˈsɪst/", "v. 坚持", "She insisted on paying."),
        ("intend", "/ɪnˈtend/", "v. 打算", "We intend to ship in May."),
        ("limit", "/ˈlɪmɪt/", "v. 限制 n. 限度", "Limit the screen time."),
        ("locate", "/ˈloʊkeɪt/", "v. 定位", "Locate the faulty part."),
        ("observe", "/əbˈzɜːrv/", "v. 观察", "Observe the pattern twice."),
        ("participate", "/pɑːrˈtɪsɪpeɪt/", "v. 参与", "Everyone participated in the test."),
        ("permit", "/pərˈmɪt/", "v. 允许", "The rules permit one guest."),
        ("quote", "/kwoʊt/", "v. 引用", "Quote one line from the text."),
        ("rely", "/rɪˈlaɪ/", "v. 依赖", "Don't rely on memory alone."),
        ("remove", "/rɪˈmuːv/", "v. 移除", "Remove the extra space."),
        ("replace", "/rɪˈpleɪs/", "v. 替换", "Replace the old battery."),
        ("solve", "/sɑːlv/", "v. 解决", "We solved the issue today."),
        ("switch", "/swɪtʃ/", "v. 切换", "Switch to simple mode."),
        ("treat", "/triːt/", "v. 对待；治疗", "Treat errors as clues."),
    ], 2, ["general"]) +
    _mk([
        ("adjacent", "/əˈdʒeɪsnt/", "adj. 相邻的", "The two rooms are adjacent."),
        ("aggregate", "/ˈæɡrɪɡət/", "adj. 总计的", "The aggregate score is high."),
        ("concede", "/kənˈsiːd/", "v. 承认；让步", "He conceded the point."),
        ("constitute", "/ˈkɑːnstɪtuːt/", "v. 构成", "These parts constitute a whole."),
        ("culminate", "/ˈkʌlmɪneɪt/", "v. 达到顶点", "The project culminated in a launch."),
        ("deduce", "/dɪˈduːs/", "v. 推断", "We deduced it from the log."),
        ("dispatch", "/dɪˈspætʃ/", "v. 分派；发送", "Dispatch the order today."),
        ("evoke", "/ɪˈvoʊk/", "v. 唤起", "The photo evokes old memories."),
        ("impartial", "/ɪmˈpɑːrʃl/", "adj. 公正的", "An impartial judge is vital."),
        ("intuition", "/ˌɪntuˈɪʃn/", "n. 直觉", "Trust your intuition sometimes."),
        ("magnitude", "/ˈmæɡnɪtuːd/", "n. 量级；大小", "The error is small in magnitude."),
        ("paradoxical", "/ˌpærəˈdɑːksɪkl/", "adj. 自相矛盾的", "It sounds paradoxical but true."),
        ("premise", "/ˈpremɪs/", "n. 前提", "The premise is questionable."),
        ("prevailing", "/prɪˈveɪlɪŋ/", "adj. 流行的；占优势的", "The prevailing view changed."),
        ("robust", "/roʊˈbʌst/", "adj. 稳健的", "We need a robust design."),
        ("subordinate", "/səˈbɔːrdɪnət/", "adj. 次要的", "That point is subordinate."),
        ("tedious", "/ˈtiːdiəs/", "adj. 乏味的", "The task is tedious but safe."),
        ("withhold", "/wɪðˈhoʊld/", "v. 暂缓给予", "They withheld the result."),
        ("discretionary", "/dɪˈskreʃəneri/", "adj. 可自行裁量的", "It is a discretionary choice."),
        ("elasticity", "/ˌiːlæˈstɪsəti/", "n. 弹性", "Price elasticity matters here."),
    ], 3, ["general"]) +
    _mk([
        ("firewall", "/ˈfaɪərwɔːl/", "n. 防火墙", "The firewall blocked the request."),
        ("socket", "/ˈsɑːkɪt/", "n. 套接字", "Open a socket and listen."),
        ("serialize", "/ˈsɪriəlaɪz/", "v. 序列化", "Serialize the object first."),
        ("payload", "/ˈpeɪloʊd/", "n. 有效载荷", "Each request carries a payload."),
        ("mutex", "/ˈmjuːteks/", "n. 互斥锁", "The mutex protects the queue."),
        ("fragmentation", "/ˌfræɡmenˈteɪʃn/", "n. 碎片化", "Memory fragmentation slows it down."),
    ], 2, ["computer"]) +
    _mk([
        ("costing", "/ˈkɔːstɪŋ/", "n. 成本核算", "Job costing tracks each order."),
        ("subsidiary", "/səbˈsɪdieri/", "n. 子公司", "The subsidiary reports to head office."),
        ("petty", "/ˈpeti/", "adj. 小额的", "Petty cash is kept in a box."),
        ("arrears", "/əˈrɪrz/", "n. 欠款", "The rent is in arrears."),
        ("remittance", "/rɪˈmɪtns/", "n. 汇款", "The remittance arrived today."),
        ("budgetary", "/ˈbʌdʒɪteri/", "adj. 预算的", "Budgetary control is strict."),
    ], 3, ["accounting"]) +
    _mk([
        ("vendor", "/ˈvendər/", "n. 供应商", "The vendor signed today."),
        ("warranty", "/ˈwɔːrənti/", "n. 保修", "The warranty covers two years."),
        ("pitch", "/pɪtʃ/", "n. 推介", "She gave a strong pitch."),
        ("retainer", "/rɪˈteɪnər/", "n. 预付服务费", "They pay a monthly retainer."),
        ("upsell", "/ˈʌpsel/", "v. 追加销售", "The agent tried to upsell."),
    ], 2, ["business"]) +
    _mk([
        ("pulse", "/pʌls/", "n. 脉搏", "Her pulse is steady."),
        ("benign", "/bɪˈnaɪn/", "adj. 良性的", "The tumor is benign."),
        ("malignant", "/məˈlɪɡnənt/", "adj. 恶性的", "The scan showed a malignant growth."),
        ("suture", "/ˈsuːtʃər/", "n. 缝合线", "The suture dissolves in weeks."),
        ("sedative", "/ˈsedətɪv/", "n. 镇静剂", "The sedative took effect fast."),
    ], 3, ["medical"]) +
    _mk([
        ("warrant", "/ˈwɔːrənt/", "n. 搜查令；授权令", "Police obtained a warrant."),
        ("tort", "/tɔːrt/", "n. 侵权", "The case is a civil tort."),
        ("lien", "/liːn/", "n. 留置权", "The bank holds a lien."),
        ("affidavit", "/ˌæfɪˈdeɪvɪt/", "n. 宣誓书", "She signed an affidavit."),
        ("covenant", "/ˈkʌvənənt/", "n. 契约条款", "The covenant restricts resale."),
    ], 3, ["law"])
)

def _build():
    """合并并去重（同一单词只保留首次出现的条目）。"""
    seen, out = set(), []
    for item in (GENERAL_EASY + GENERAL_HARD + GENERAL_ULTIMATE +
                 COMPUTER + ACCOUNTING + BUSINESS + MEDICAL + LAW + EXTRA + EXTRA2):
        if item["w"] in seen:
            continue
        seen.add(item["w"])
        out.append(item)
    return out


WORDS = _build()


def count_of(cat, level):
    """某分类某难度的词量，用于界面显示可选范围。"""
    return sum(1 for w in WORDS if cat in w["cats"] and w["lv"] == level)


def pick_pool(cat, level):
    """返回指定分类 + 难度的词条索引列表。"""
    pool = [i for i, w in enumerate(WORDS) if cat in w["cats"] and w["lv"] == level]
    if pool:
        return pool
    pool = [i for i, w in enumerate(WORDS) if cat in w["cats"]]
    if pool:
        return pool
    return [i for i, w in enumerate(WORDS) if "general" in w["cats"]] or list(range(len(WORDS)))


if __name__ == "__main__":
    for code, name in CATEGORIES:
        print(name, [count_of(code, lv) for lv, _ in LEVELS])
    print("总词数:", len(WORDS))

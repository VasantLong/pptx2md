## 第一章 电子商务安全 page 7 (s007_2) faa81597f9 382x276 slide_chars=10 vl_sec=2.63

**VL blocks:**
[text] 一元买iPhone
一元买金条
一元买汽车


**VL md:**
```
一元买iPhone

一元买金条

一元买汽车


```

**qwen3-vl ref:**
```
### 一元买iPhone
### 一元买金条
### 一元买汽车
#### 屌丝变土豪
```

**rapidocr+alpha lines:**
```
一元买IPhone
一元买金条
一元买汽车
席丝变士豪
```

---

## 第一章 电子商务安全 page 42 (s042_1) fe1805414a 728x264 slide_chars=6 vl_sec=2.83

**VL blocks:**
[image] 明文
加密
密文
解密
明文
发送方
接收方
私有密钥
安全的秘密通道
私有密钥

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_8_20_728_252.jpg" alt="Image" width="98%" />

明文
加密
密文
解密
明文
发送方
接收方
私有密钥
安全的秘密通道
私有密钥

</div>

```

**qwen3-vl ref:**
```
### 加密与解密流程

- 发送方：
  - 输入：明文
  - 操作：加密
  - 输出：密文
  - 使用：私有密钥

- 安全的秘密通道：
  - 传输：密文（从发送方到接收方）
  - 传输：私有密钥（从发送方到接收方）

- 接收方：
  - 输入：密文
  - 操作：解密
  - 输出：明文
  - 使用：私有密钥

#### 流程图

明文 → 加密 → 密文 → 解密 → 明文

私有密钥 → 安全的秘密通道 → 私有密钥

发送方 → 加密 → 安全的秘密通道 → 解密 → 接收方
```

**rapidocr+alpha lines:**
```
明文
密文
明文
加密
解密
发送方
接收方
私有密钥
安全的秘密通道
私有密钥
```

---

## 第一章 电子商务安全 page 43 (s043_1) 29783c0ac0 476x284 slide_chars=6 vl_sec=3.04

**VL blocks:**
[image] 原始数据：

我明天上午
十点到家。

原始数据：

我明天上午
十点到家。

原始数据：

我明天上午
十点到家。
加密

加密
发送方
加密密文：
8Tjdg50PltmD5q
wMnBikL42aLk
解密
接收方

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_3_0_466_282.jpg" alt="Image" width="97%" />

原始数据：

我明天上午
十点到家。

原始数据：

我明天上午
十点到家。

原始数据：

我明天上午
十点到家。
加密

加密
发送方
加密密文：
8Tjdg50PltmD5q
wMnBikL42aLk
解密
接收方

</div>

```

**qwen3-vl ref:**
```
### 对称加密原理示意图

- **发送方**
  - 原始数据：我明天上午十点到家。
  - 加密 → 加密密文：8Tjdg50PltmD5qwMnBikL42aLk
  - 秘钥 → 加密过程

- **接收方**
  - 加密密文：8Tjdg50PltmD5qwMnBikL42aLk
  - 解密 → 原始数据：我明天上午十点到家。
  - 秘钥 → 解密过程

- **秘钥**
  - 连接发送方和接收方，用于加密和解密过程。
```

**rapidocr+alpha lines:**
```
原始数据：
秘钥
原始数据：
我明天上午
我明天上午
十点到家
十点到家.
加密
解密
发送方
接收方
加密密文：
8Tjdg50PitmD5q
wMnBikL42aLk
```

---

## 第一章 电子商务安全 page 48 (s048_1) 07de1f82af 482x258 slide_chars=8 vl_sec=3.08

**VL blocks:**
[image] 认证机构
tom的公钥
tom的私钥
明文
密文
明文
mary
加密
解密
tom

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_0_0_477_256.jpg" alt="Image" width="98%" />

认证机构
tom的公钥
tom的私钥
明文
密文
明文
mary
加密
解密
tom

</div>

```

**qwen3-vl ref:**
```
### 非对称加密流程图

- **认证机构**
  - → tom的公钥
  - → tom的私钥

- **mary**
  - 明文
  - → 加密（使用 tom的公钥）
  - → 密文

- **tom**
  - 密文
  - → 解密（使用 tom的私钥）
  - → 明文
```

**rapidocr+alpha lines:**
```
认证
机构
tom的公钥
tom的私钥
明文
密文
明文
Aiew
加密
解密
tom
```

---

## 第一章 电子商务安全 page 49 (s049_1) 4875e97d7d 554x256 slide_chars=8 vl_sec=9.44

**VL blocks:**
[image] B的公钥 B的私钥

密文
加密
Internet 解密
明文
[vision_footnote] B方

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_3_3_547_191.jpg" alt="Image" width="98%" />

B的公钥 B的私钥

密文
加密
Internet 解密
明文

</div>


B方
```

**qwen3-vl ref:**
```
### 非对称加密通信流程

- A方：
  - 明文
  - → 加密（使用B的公钥）
  - → 密文
  - → 通过 Internet 发送

- B方：
  - 密文
  - → 解密（使用B的私钥）
  - → 明文
```

**rapidocr+alpha lines:**
```
B的公钥
B的私钥
密文
加密
解密
Internet
明文
明文
A方
B防
```

---

## 第一章 电子商务安全 page 49 (s049_2) e4d9342e7e 578x216 slide_chars=8 vl_sec=2.75

**VL blocks:**
[image] A的私钥

密文

加密

Internet

解密

明文
[figure_title] 明文

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_0_0_575_171.jpg" alt="Image" width="99%" />

A的私钥

密文

加密

Internet

解密

明文

</div>


<div style="text-align: center;">明文</div>

```

**qwen3-vl ref:**
```
### 数字签名的原理

- A方：
  - 明文
  - → 加密（使用 A的私钥）
  - → 密文（通过 Internet 传输）
- B方：
  - 密文
  - → 解密（使用 A的公钥）
  - → 明文
```

**rapidocr+alpha lines:**
```
A的私钥
A的公钥
密文
加密
解密
Internet
明文
明文
数字签名的原理
A方
B防
```

---

## 第一章 电子商务安全 page 50 (s050_1) f0e182c88b 678x390 slide_chars=8 vl_sec=3.1

**VL blocks:**
[image] 加密密钥
公司财务报告
销售额：186,000$
利润：36,000$
加密
Adsbuseq4132lqfqfh%
&^$$89234543
Adsbuseq4132lqfqfh%
解密
公司财务报告
销售额：186,000$
利润：36,000$

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_7_1_678_390.jpg" alt="Image" width="98%" />

加密密钥
公司财务报告
销售额：186,000$
利润：36,000$
加密
Adsbuseq4132lqfqfh%
&^$$89234543
Adsbuseq4132lqfqfh%
解密
公司财务报告
销售额：186,000$
利润：36,000$

</div>

```

**qwen3-vl ref:**
```
### 加密与解密流程图

- 公司财务报告
  - 销售额: 186,000$
  - 利润: 36,000$
- 加密密钥 → 加密 → Adsbusseq4132lqfqfh%&^$89234543
- Internet
- Adsbusseq4132lqfqfh%&^$89234543 → 解密密钥 → 解密 → 公司财务报告
  - 销售额: 186,000$
  - 利润: 36,000$
```

**rapidocr+alpha lines:**
```
加密密钥
公司财务报告
销售额：186.000$
加密
Adsbuseq4132lqfqfh%
利润：36.000$
&5589234543
Internet
解密密钥
公司财务报告
&5$89234543
解密
销售额：186.000$
利润：36.000$
```

---

## 第一章 电子商务安全 page 52 (s052_1) 4f652b935d 332x210 slide_chars=8 vl_sec=18.6

**VL blocks:**
[image] 加密

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_3_4_328_206.jpg" alt="Image" width="97%" />

加密

</div>

```

**qwen3-vl ref:**
```
### 密码学基本原理示意图

- **发送方**：
  - 原始数据：我明天上午十点到家。
  - 使用“密钥”进行“加密”操作。
  - 输出：加密密文：8Tjdg50PitmD5qwMnBikL42aLk

- **接收方**：
  - 接收加密密文：8Tjdg50PitmD5qwMnBikL42aLk
  - 使用“密钥”进行“解密”操作。
  - 输出：原始数据：我明天上午十点到家。

- **密钥**：
  - 由发送方和接收方共享。
  - 用于加密和解密过程。

#### 加密与解密流程

- 原始数据 → 加密 → 加密密文
- 加密密文 → 解密 → 原始数据

#### 关键要素

- **原始数据**：明文信息，如“我明天上午十点到家”。
- **密钥**：用于加密和解密的共享密钥。
- **加密**：将原始数据转换为不可读的密文。
- **解密**：将密文还原为原始数据。
```

**rapidocr+alpha lines:**
```
原始数据：
原始数据：
我明天上午
我明天上午
十点到家
十点到家
加密
裤
发送方
接收方
加密密文：
8Tidg50PItmD5g
wMnBikL42aLk
```

---

## 第一章 电子商务安全 page 55 (s055_1) 76b191aeab 774x432 slide_chars=12 vl_sec=2.6

**VL blocks:**
[image] 发送方
①
加密过程
明文 密文
②
①
③
加密过程
被加密的密钥

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_30_30_280_416.jpg" alt="Image" width="32%" />

发送方
①
加密过程
明文 密文
②
①
③
加密过程
被加密的密钥

</div>

```

**qwen3-vl ref:**
```
### 密码学通信流程图

#### 发送方

- 明文 → 加密过程 → 密文
- 密钥 → 加密过程 → 被加密的密钥
- ①：明文与密钥的加密过程
- ②：密钥的加密过程
- ③：被加密的密钥

#### 传输过程

- 密文 → 接收方
- 被加密的密钥 → 接收方

#### 接收方

- 密文 → 解密过程 → 明文
- 被加密的密钥 → 解密过程 → 密钥
- ④：接收方获取密文
- ⑤：接收方获取密钥
- ⑥：接收方解密得到明文

#### 流程总结

- 发送方将明文和密钥分别加密，得到密文和被加密的密钥。
- 密文和被加密的密钥通过网络传输至接收方。
- 接收方先用密钥解密得到原始密钥，再用原始密钥解密密文，得到明文。
```

**rapidocr+alpha lines:**
```
发送方
接收方
加密过程
解密过程
密钥
明文
密文
被加密
的密钥
密文
密文
加密过程
3
解密过程
被加密
被加密
被加密
密文
明文
的密钥
的密钥
的密钥
```

---

## 第一章 电子商务安全 page 57 (s057_1) fcb060e266 734x296 slide_chars=4 vl_sec=2.81

**VL blocks:**
[image] 用mary的公钥加密

用mary的私钥解密

明文

对称式密钥
加密

对称式密钥
解密

制作数字信封

解开数字信封

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_2_0_726_294.jpg" alt="Image" width="98%" />

用mary的公钥加密

用mary的私钥解密

明文

对称式密钥
加密

对称式密钥
解密

制作数字信封

解开数字信封

</div>

```

**qwen3-vl ref:**
```
### 制作数字信封

- 用 mary 的公钥加密 → ② → 红色钥匙图标
- 明文 → ① → 对称式密钥加密 → 卷轴状密文
- ③ → 合并步骤

### 解开数字信封

- 用 mary 的私钥解密 → ④ → 红色钥匙图标
- 卷轴状密文 → ⑤ → 对称式密钥解密 → 明文
```

**rapidocr+alpha lines:**
```
用mary的公钥加密
用mary的
私钥解密
明文
明文
对称式密钥
对称式密钥
加密
解密
制作数字信封
解开数字信封
```

---

## 第一章 电子商务安全 page 58 (s058_1) 1ee2319e8e 836x276 slide_chars=4 vl_sec=2.86

**VL blocks:**
[text] ①
[image] U
加密
明文
密文
数字信封
④
对称密钥
+
Internet
④
对称密钥
密文
明文
解密
接收方公钥
加密

**VL md:**
```
①

<div style="text-align: center;"><img src="imgs/img_in_image_box_21_27_811_271.jpg" alt="Image" width="94%" />

U
加密
明文
密文
数字信封
④
对称密钥
+
Internet
④
对称密钥
密文
明文
解密
接收方公钥
加密

</div>

```

**qwen3-vl ref:**
```
### 密码学混合加密流程图

#### ① 加密阶段
- 明文 → 加密 → 密文
- 对称密钥 → 接收方公钥加密 → 数字信封

#### ② 发送阶段
- 密文 + 数字信封 → Internet

#### ③ 接收方解密阶段
- 数字信封 → 接收方私钥解密 → 对称密钥
- 密文 → 解密 → 明文

#### ④ 最终解密阶段
- 对称密钥 → 解密密文 → 明文
```

**rapidocr+alpha lines:**
```
接收方私钥
解密
1
加密
明文
密文
数字信封
对称密钥
+
Internet
对称密钥
数字信封
密文
明文
解密
接收方公钥
加密
```

---

## 第一章 电子商务安全 page 59 (s059_1) 240f79ec41 520x358 slide_chars=4 vl_sec=2.99

**VL blocks:**
[paragraph_title] 数字信封技术
[image] 发送方
对称密钥
加密过程
明文
接收方
对称密钥
接收方
加密过程
明文
接收方
对称密钥
加密过程
明文
接收方
对称密钥
加密过程
明文

**VL md:**
```
## 数字信封技术

<div style="text-align: center;"><img src="imgs/img_in_image_box_17_61_488_346.jpg" alt="Image" width="90%" />

发送方
对称密钥
加密过程
明文
接收方
对称密钥
接收方
加密过程
明文
接收方
对称密钥
加密过程
明文
接收方
对称密钥
加密过程
明文

</div>

```

**qwen3-vl ref:**
```
### 数字信封技术

#### 发送方
- 明文
- 对称密钥 → 加密过程 → 数据密文
- 接收方公钥 → 加密过程 → 被加密的密钥
- 对称密钥 → 加密过程 → 被加密的密钥

#### 接收方
- 数据密文 → 解密过程 → 密文
- 被加密的密钥 → 解密过程 → 对称密钥
- 对称密钥 → 解密过程 → 明文

#### 流程说明
- 发送方使用对称密钥加密明文，生成数据密文。
- 发送方使用接收方的公钥加密对称密钥，生成被加密的密钥。
- 接收方使用自己的私钥解密被加密的密钥，得到对称密钥。
- 接收方使用对称密钥解密数据密文，得到明文。
```

**rapidocr+alpha lines:**
```
数字信封技术
发送方
接收方
接收方
数据
披加密
密文
的密们
提收方
公
对称
对存密明
加密过程
解洲过程
的密期
数期
```

---

## 第一章 电子商务安全 page 66 (s066_1) 67f0a0fe9b 628x352 slide_chars=4 vl_sec=2.58

**VL blocks:**
[vision_footnote] 乙方

**VL md:**
```
乙方
```

**qwen3-vl ref:**
```
### 消息完整性验证流程

#### 甲方操作
- 原文 → Hash函数 → 消息摘要

#### 传输过程
- 消息摘要 → Internet → 乙方

#### 乙方操作
- 原文 → Hash函数 → 消息摘要
- 消息摘要（接收） → 一致否？ → 判断结果
  - Y → 消息真实
  - N → 消息被篡改
```

**rapidocr+alpha lines:**
```
Hash函数
消息摘要
消息真实
原文
原文
Hash函数
Internet
一致否？
消息被改
消息摘要
消息摘要
甲方
乙方
```

---

## 第一章 电子商务安全 page 67 (s067_1) 6b1ffe70ae 674x358 slide_chars=12 vl_sec=3.02

**VL blocks:**
[image] 发送方A
接收方B
hash函数
明文
明文
消息摘要
hash函数
Internet
比较
A的私钥加密
A的公钥解密
消息摘要签名过程
签名的消息摘要
签名的消息摘要
签名中的消息摘要
验证过程
消息摘要

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_3_3_671_356.jpg" alt="Image" width="99%" />

发送方A
接收方B
hash函数
明文
明文
消息摘要
hash函数
Internet
比较
A的私钥加密
A的公钥解密
消息摘要签名过程
签名的消息摘要
签名的消息摘要
签名中的消息摘要
验证过程
消息摘要

</div>

```

**qwen3-vl ref:**
```
### 数字签名过程示意图

#### 发送方A
- 明文 → hash函数 → 消息摘要
- 消息摘要 → A的私钥加密 → 签名的消息摘要
- 签名的消息摘要 → Internet → 接收方B

#### 接收方B
- 签名的消息摘要 → A的公钥解密 → 消息摘要
- 明文 → hash函数 → 消息摘要
- 消息摘要（来自解密） → 比较 → 消息摘要（来自hash）

#### 流程说明
- 发送方A：
  - 对明文使用hash函数生成消息摘要。
  - 使用自己的私钥对消息摘要进行加密，生成“签名的消息摘要”。
  - 将“签名的消息摘要”通过Internet发送给接收方B。
- 接收方B：
  - 使用发送方A的公钥对收到的“签名的消息摘要”进行解密，得到消息摘要。
  - 对收到的明文使用hash函数生成消息摘要。
  - 将解密得到的消息摘要与自己生成的消息摘要进行比较。
  - 如果两者一致，则签名验证成功。
```

**rapidocr+alpha lines:**
```
发送方A
接收方B
hash函数
明文
明文
消息摘要
hash函数
Internet
比较
A的私钥加密
A的公钥解密
消息摘要
签名过程
签名的
签名的
验证过程
消息摘要
消息摘要
消息摘要
```

---

## 第一章 电子商务安全 page 68 (s068_1) 8bc7c5f44f 1062x936 slide_chars=12 vl_sec=2.68

**VL blocks:**
[footer_image] 前端进阶之旅

**VL md:**
```

```

**qwen3-vl ref:**
```
### 原文
- 原文 → SHA-2 → 9e13f978d7e15c761e
- 原文 → SHA-2 → 9e13f978d7e15c761e → 数字签名（私钥加密）
- 数字签名 → 公钥解密 → 9e13f978d7e15c761e
- 9e13f978d7e15c761e → 比对 → 9e13f978d7e15c761e

#### 数字签名
- 私钥加密
- 公钥解密
```

**rapidocr+alpha lines:**
```
原文
SHA-2
9e13f978d
7e15c76le
比对
SHA-2
9e13f978d
9e13f978d
7e15c761e
7e15c76le
数字签名
私钥加密
公钥解密
前端进阶之旅
```

---

## 第一章 电子商务安全 page 70 (s070_1) f9992c241b 746x352 slide_chars=9 vl_sec=3.38

**VL blocks:**
[figure_title] 发送方A
[text] 接收方B
[image] 发送方A

明文信息
Hash
消息摘要
M1
加密
数字签名
B的私有密钥
数字
信封
数字签名
B的私有密钥
数字签名
明文信息
Hash
消息摘要
M2

明文信息
加密
密文
密文
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
A的公开密钥
B的公开密钥

**VL md:**
```
<div style="text-align: center;">发送方A</div>


接收方B

<div style="text-align: center;"><img src="imgs/img_in_image_box_22_27_727_327.jpg" alt="Image" width="94%" />

发送方A

明文信息
Hash
消息摘要
M1
加密
数字签名
B的私有密钥
数字
信封
数字签名
B的私有密钥
数字签名
明文信息
Hash
消息摘要
M2

明文信息
加密
密文
密文
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
对称密钥
+
A的公开密钥
B的公开密钥

</div>

```

**qwen3-vl ref:**
```
### 发送方A

- 明文信息 → Hash → 消息摘要 M1 → 加密 → 数字签名
- 明文信息 + 数字签名 → 加密（对称密钥） → 密文
- 对称密钥 → 加密（B的公开密钥） → 数字信封
- 密文 + 数字信封 → （发送给接收方B）

### 接收方B

- 数字信封 → 解密（B的私有密钥） → 对称密钥
- 密文 → 解密（对称密钥） → 明文信息
- 明文信息 → Hash → 消息摘要 M2
- 数字签名 → 解密（A的公开密钥） → 消息摘要 M1
- 消息摘要 M1 → 比较 → 消息摘要 M2

---

#### 流程说明：

1. 发送方A：
   - 对明文信息进行Hash运算，得到消息摘要M1。
   - 用私钥对M1进行加密，生成数字签名。
   - 用对称密钥加密明文信息，生成密文。
   - 用B的公开密钥加密对称密钥，生成数字信封。
   - 将密文、数字信封和数字签名打包发送给接收方B。

2. 接收方B：
   - 用私钥解密数字信封，得到对称密钥。
   - 用对称密钥解密密文，得到明文信息。
   - 对明文信息进行Hash运算，得到消息摘要M2。
   - 用A的公开密钥解密数字签名，得到消息摘要M1。
   - 比较M1和M2，验证消息完整性与真实性。
```

**rapidocr+alpha lines:**
```
发送方A
接收方B
明文信息
Hash
数字签名
B的私有言钥
M
数学
信封
对称钥
明文信息
明文信息
Hash
A2
文
加蕾
密文
对称空钥
对称钥
密文
解密
数字签名
比
数字签名
较
数子
数学
信封
数字签名
合联
对称
信封
解密
B的公开密钥
A的公开案们
```

---

## 第一章 电子商务安全 page 100 (s100_1) d37ae4d24b 2336x1312 slide_chars=10 vl_sec=3.66

**VL blocks:**
[text] 本站支持IPv6
[header_image] ← → C cfca.com.cn
[header_image] 更新
[text] 首页
[text] 产品介绍
[text] 解决方案
[text] 信息安全服务
[header_image] CFCA
中国金融认证中心
[text] 下载专区
[text] 服务支持
[text] 关于我们
[text] 旗下品牌
[paragraph_title] 重危机 创市场
优服务 敢担当
[text] 01 02 03 04 05 06 07
[image] 
[text] 全球信任产品
[image] 𬀪
[text] CM CFCA开放平台
[image] 目
[text] CPS
[image]  $ \downarrow $
[text] 数字证书服务协议
[footer_image] 😞
[footer] TOP ㅅ

**VL md:**
```
本站支持IPv6

首页

产品介绍

解决方案

信息安全服务

下载专区

服务支持

关于我们

旗下品牌

## 重危机 创市场 优服务 敢担当

01 02 03 04 05 06 07

<div style="text-align: center;"><img src="imgs/img_in_image_box_261_1103_316_1154.jpg" alt="Image" width="2%" />



</div>


全球信任产品

<div style="text-align: center;"><img src="imgs/img_in_image_box_748_1106_803_1155.jpg" alt="Image" width="2%" />

𬀪

</div>


CM CFCA开放平台

<div style="text-align: center;"><img src="imgs/img_in_image_box_1331_1105_1387_1153.jpg" alt="Image" width="2%" />

目

</div>


CPS

<div style="text-align: center;"><img src="imgs/img_in_image_box_1724_1104_1776_1152.jpg" alt="Image" width="2%" />

 $ \downarrow $

</div>


数字证书服务协议
```

**qwen3-vl ref:**
```
### CFCA 中国金融认证中心

#### 主标语
- 重危机 创市场
- 优服务 敢担当

#### 导航菜单
- 首页
- 产品介绍
- 解决方案
- 信息安全服务
- 下载专区
- 服务支持
- 关于我们
- 旗下品牌

#### 页面功能模块
- 全球信任产品
- CFCA开放平台
- CPS
- 数字证书服务协议

#### 页面提示
- 本站支持IPv6

#### 页面底部
- TOP ↑
```

**rapidocr+alpha lines:**
```
→C
cfca.com.cn
更新
本站支持IPv6
CFCΛ
首页
产品介绍
解决方案
信息安全服务
中国金融认证中心
下载专区
服务支持
关于我们
旗下品牌
重危机
创市场
优服务
敢担当
01
02
03
04
05
06
07
全球信任产品
CFCA开放平台
CPS
个
数字证书服务协议
TOP六
```

---

## 第一章 电子商务安全 page 113 (s113_1) 06a0fb8079 548x356 slide_chars=5 vl_sec=76.74

**VL blocks:**
[image] 在旋转账
(数字时间戳)

解密账单
银行网站
(节点密码机)
分行
(安全站点)
在跳支付
加密链路
(表单签名/加密)
用户
总行
转账消息反馈
分行
(安全电子邮件)
公网部分
电子账单签收
(文档电子签名加密)
内网部分
[figure_title] 安全网上银行
[figure_title] 内网部分

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_26_16_532_309.jpg" alt="Image" width="92%" />

在旋转账
(数字时间戳)

解密账单
银行网站
(节点密码机)
分行
(安全站点)
在跳支付
加密链路
(表单签名/加密)
用户
总行
转账消息反馈
分行
(安全电子邮件)
公网部分
电子账单签收
(文档电子签名加密)
内网部分

</div>


<div style="text-align: center;">安全网上银行</div>


<div style="text-align: center;">内网部分</div>

```

**qwen3-vl ref:**
```
### 安全网上银行

#### 公网部分
- 用户
  - SSL（安全站点）
    - 银行网站
      - 在线转账（数字时间戳）
        - 解密账单（节点密码机） → 分行
      - 在线支付（表单签名/加密）
        - 转账消息反馈（安全电子邮件）
          - 电子账单签收（文档电子签名加密）
        - → 分行
- 加密链路 → 总行
- 银行内部业务

#### 内网部分
- 分行
- 总行

#### 安全网上银行
- 公网部分 → 内网部分 → 银行内部业务
```

**rapidocr+alpha lines:**
```
在绒转账
（数字时间戳）
解在账单
银行网站
（节点套码机）
分行
SSL
（安全站点）
在线支付
加密链路
（表单签名/加密）
用户
总行
转账消息反馈
银行内部业务
（安全电子邮件）
分行
电子账单签收
公网部分
（文档电子签名加密）
内网部分
安全网上银行
```

---

## 第一章 电子商务安全 page 116 (s116_1) 5add720f07 432x374 slide_chars=27 vl_sec=2.67

**VL blocks:**
[image] 持卡人

Internet

在线商家
支付网关
认证中心

金融专网
发卡银行
收单银行

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_5_4_428_358.jpg" alt="Image" width="97%" />

持卡人

Internet

在线商家
支付网关
认证中心

金融专网
发卡银行
收单银行

</div>

```

**qwen3-vl ref:**
```
### 电子支付系统架构图

- 持卡人
  - → Internet
    - → 支付网关
      - → 金融专网
        - → 发卡银行
        - → 收单银行
- 在线商家
  - → Internet
    - → 认证中心
      - → 支付网关
        - → 金融专网
          - → 收单银行
- 认证中心
  - → 支付网关
    - → 金融专网
      - → 收单银行
- 发卡银行
  - → 金融专网
    - → 支付网关
      - → Internet
        - → 持卡人
- 收单银行
  - → 金融专网
    - → 支付网关
      - → Internet
        - → 在线商家
```

**rapidocr+alpha lines:**
```
持卡人
Internet
在线商家
支付网关
认证中心
金融专网
发卡银行
收单银行
```

---

## 第一章 电子商务安全 page 118 (s118_1) 28d2ca878a 454x260 slide_chars=5 vl_sec=2.58

**VL blocks:**
[image] 协商
审核
订单
确认
商家
确认
支付网关
订单
确认
审核
审核
认证中心
发卡银行

**VL md:**
```
<div style="text-align: center;"><img src="imgs/img_in_image_box_17_25_438_237.jpg" alt="Image" width="92%" />

协商
审核
订单
确认
商家
确认
支付网关
订单
确认
审核
审核
认证中心
发卡银行

</div>

```

**qwen3-vl ref:**
```
### 支付流程图

- 持卡人
  - 协商 → 商家
  - 订单 → 商家
  - 确认 ← 商家
  - 认证 → 认证中心

- 商家
  - 审核 → 支付网关
  - 确认 ← 支付网关
  - 认证 → 认证中心

- 支付网关
  - 审核 → 收单银行
  - 确认 ← 收单银行
  - 认证 → 认证中心

- 收单银行
  - 审核 → 发卡银行
  - 审核 ← 发卡银行

- 认证中心
  - 认证 ← 持卡人
  - 认证 ← 商家
  - 认证 ← 支付网关

- 发卡银行
  - 审核 ← 收单银行
```

**rapidocr+alpha lines:**
```
协商
持卡人
商家
审核
收单银行
订单
支付
确认
网关
确认
认证
认证
认证
审核
审核
认证中心
发卡银行
```

---

## 第二章 网络营销-1 page 12 (s012_1) a403bb6b0b 1684x960 slide_chars=0 vl_sec=2.94

**VL blocks:**
[paragraph_title] 皇帝的女儿不愁嫁
[text] 我就这样，你要怎么这！
[seal] 
[paragraph_title] 壁垒
[text] 竞争者

**VL md:**
```
## 皇帝的女儿不愁嫁

我就这样，你要怎么这！

<div style="text-align: center;"><img src="imgs/img_in_seal_box_384_136_1421_871.jpg" alt="Image" width="61%" /></div>


## 壁垒

竞争者
```

**qwen3-vl ref:**
```

```

**rapidocr+alpha lines:**
```
皇帝的女儿不愁嫁
我就这样，
你要怎么这！
壁垒
竞争者
顾客
```

---

## 第二章 网络营销-1 page 14 (s014_1) d3de85f9dc 1464x736 slide_chars=0 vl_sec=2.91

**VL blocks:**
[text] 营销近视症
过分追求完美，无视市场变化
无视消费者活动和推销活动
[paragraph_title] 顾客需求
[image] 中国大学MOOC产品
[paragraph_title] 产品

**VL md:**
```
营销近视症

过分追求完美，无视市场变化

无视消费者活动和推销活动

## 顾客需求

<div style="text-align: center;"><img src="imgs/img_in_image_box_904_0_1449_674.jpg" alt="Image" width="37%" />

中国大学MOOC产品

</div>


## 产品
```

**qwen3-vl ref:**
```

```

**rapidocr+alpha lines:**
```
营销近视症
过分追求完美，无视市场变化
无视消费者活动和推销活动
顾客
产品
需求
```

---

## 第二章 网络营销-1 page 24 (s024_1) e09aa60cd7 1396x726 slide_chars=0 vl_sec=2.83

**VL blocks:**
[header_image] ?
[paragraph_title] 什么是网络营销?
[paragraph_title] 网络
[paragraph_title] 营销
[paragraph_title] 网络
营销

**VL md:**
```
## 什么是网络营销?

## 网络

## 营销

## 网络 营销
```

**qwen3-vl ref:**
```
### 什么是网络营销？

- 网络
- +
- 营销
- =
- 网络营销
```

**rapidocr+alpha lines:**
```
什么是网络营销？
网络
网络
营销
营销
```

---

## 第二章 网络营销-1 page 41 (s041_1) 48b681d610 1800x966 slide_chars=0 vl_sec=2.61

**VL blocks:**
[paragraph_title] 1 网络营销对传统营销的异同点
[paragraph_title] 不同点
[chart] 

**VL md:**
```
## 1 网络营销对传统营销的异同点

## 不同点

<div style="text-align: center;"><img src="imgs/img_in_chart_box_522_196_1671_910.jpg" alt="Image" width="63%" />



</div>

```

**qwen3-vl ref:**
```

```

**rapidocr+alpha lines:**
```
网络营销对传统营销的异同点
01
消费群体不同
不同点
02
市场形态不同
03
竞争状态不同
```

---

## 第二章 网络营销-1 page 51 (s051_1) 052cca4c38 1934x878 slide_chars=0 vl_sec=2.84

**VL blocks:**
[paragraph_title] 3 网络营销与传统营销的整合
[paragraph_title] 网络营销不会取代传统营销
[image] 
[paragraph_title] 冲击≠完全取代
[text] 相互影响
[text] 相互补充
[text] 相互促进
[text] 实现相互融合的内在统一

**VL md:**
```
## 3 网络营销与传统营销的整合

## 网络营销不会取代传统营销

<div style="text-align: center;"><img src="imgs/img_in_image_box_26_378_793_870.jpg" alt="Image" width="39%" />



</div>


## 冲击≠完全取代

相互影响

相互补充

相互促进

实现相互融合的内在统一
```

**qwen3-vl ref:**
```
### 3 网络营销与传统营销的整合

#### 网络营销不会取代传统营销

- 冲击≠完全取代
  - 相互影响
  - 相互补充
  - 相互促进
- 实现相互融合的内在统一
```

**rapidocr+alpha lines:**
```
3
网络营销与传统营销的整合
网络营销不会取代传统营销
冲击+完全取代
相互影响
相互补充
相互促进
实现相互融合的内在统一
```

---

## 第二章 网络营销-1 page 57 (s057_1) ae24c40945 1804x930 slide_chars=0 vl_sec=2.78

**VL blocks:**
[paragraph_title] 1 直复营销理论
[text] • 直接邮寄营销
[text] • 目录营销
[text] 三
- 电话营销
[text] 
[text] • 直接反应电视营销
[text] 五
• 直接反应印刷营销
[text] 
[text] • 直接反应广播营销
[text] • 网络营销

**VL md:**
```
## 1 直复营销理论

• 直接邮寄营销

• 目录营销

三

- 电话营销



• 直接反应电视营销

五

• 直接反应印刷营销



• 直接反应广播营销

• 网络营销
```

**qwen3-vl ref:**
```
### 1 直复营销理论

- 直接邮寄营销
- 目录营销
- 电话营销
- 直接反应电视营销
- 直接反应印刷营销
- 直接反应广播营销
- 网络营销
```

**rapidocr+alpha lines:**
```
直复营销理论
直接邮寄营销
直接反应印刷营销
五
目录营销
直接反应广播营销
六
电话营销
网络营销
七
直接反应电视营销
```

---

## 第二章 网络营销-1 page 58 (s058_2) ac7e0f4e42 1722x672 slide_chars=0 vl_sec=2.72

**VL blocks:**
[text] • 目标顾客选择更精确 • 强调与顾客的关系 • 激励顾客立即反应 • 营销战略的隐蔽性 关注顾客终生价值和长期沟通
[footer_image] G
电子商务学院
Electronic Commerce College

**VL md:**
```
• 目标顾客选择更精确 • 强调与顾客的关系 • 激励顾客立即反应 • 营销战略的隐蔽性 关注顾客终生价值和长期沟通
```

**qwen3-vl ref:**
```
### 一
- 目标顾客选择更精确

### 二
- 强调与顾客的关系

### 三
- 激励顾客立即反应

### 四
- 营销战略的隐蔽性

### 五
- 关注顾客终生价值和长期沟通

电子商务学院
```

**rapidocr+alpha lines:**
```
五
一
四
关注顾客终
目标顾客
强调与顾
激励顾客
营销战略
生价值和长
选择更精
客的关系
立即反应
的隐蔽性
期沟通
确
电子商务学院
Electronic Connerce Coll
```

---

## 第二章 网络营销-1 page 66 (s066_1) 868eae5b75 1522x962 slide_chars=0 vl_sec=2.77

**VL blocks:**
[paragraph_title] 2 关系营销理论
[paragraph_title] 关系营销原则
[text] 主动沟通
[text] 承诺信任
[text] 互惠

**VL md:**
```
## 2 关系营销理论

## 关系营销原则

主动沟通

承诺信任

互惠
```

**qwen3-vl ref:**
```
### 2 关系营销理论

#### 关系营销原则

- 主动沟通
- 承诺信任
- 互惠
```

**rapidocr+alpha lines:**
```
2
关系营销理论
关系营销原则
主动沟通
承诺信任
互惠
```

---

## 第二章 网络营销-1 page 67 (s067_1) 46467de5ae 1792x898 slide_chars=0 vl_sec=2.77

**VL blocks:**
[paragraph_title] 2 关系营销理论
[image] ⑪
[paragraph_title] 关系营销的本质特征
[paragraph_title] 双向沟通
[text] 合作双赢
[text] 情感亲密
[text] 过程控制

**VL md:**
```
## 2 关系营销理论

<div style="text-align: center;"><img src="imgs/img_in_image_box_255_183_413_310.jpg" alt="Image" width="8%" />

⑪

</div>


## 关系营销的本质特征

## 双向沟通

合作双赢

情感亲密

过程控制
```

**qwen3-vl ref:**
```
### 2 关系营销理论

#### 关系营销的本质特征

- 双向沟通
- 合作双赢
- 情感亲密
- 过程控制
```

**rapidocr+alpha lines:**
```
2
关系营销理论
关系营销的本质特征
双向沟通
合作双赢
情感亲密
过程控制
```

---

## 第二章 网络营销-1 page 70 (s070_1) 08b20fa051 1934x1114 slide_chars=0 vl_sec=3.04

**VL blocks:**
[paragraph_title] 3 病毒营销理论
[paragraph_title] 什么是病毒营销?
[image] 1984年1月1日
[image] 1980
[image] U
[footer_image] 电子商务学院
Electronic Commerce College

**VL md:**
```
## 3 病毒营销理论

## 什么是病毒营销?

<div style="text-align: center;"><img src="imgs/img_in_image_box_74_326_306_550.jpg" alt="Image" width="11%" />

1984年1月1日

</div>


<div style="text-align: center;"><img src="imgs/img_in_image_box_43_635_433_995.jpg" alt="Image" width="20%" />

1980

</div>


<div style="text-align: center;"><img src="imgs/img_in_image_box_538_368_1846_1034.jpg" alt="Image" width="67%" />

U

</div>

```

**qwen3-vl ref:**
```

```

**rapidocr+alpha lines:**
```
3
病毒营销理论
什么是病毒营销？
电子商务学院
Electronic Coanerce College
```

---

## 第二章 网络营销-1 page 72 (s072_1) 4bbe26470e 1912x1000 slide_chars=0 vl_sec=2.75

**VL blocks:**
[paragraph_title] 3 病毒营销理论
[image] ⑪
[paragraph_title] 病毒营销的特点
[text] 有吸引力的病原体
[text] 几何倍数的传播速度
[text] 高效率的接收
[text] 更新速度快

**VL md:**
```
## 3 病毒营销理论

<div style="text-align: center;"><img src="imgs/img_in_image_box_237_184_388_310.jpg" alt="Image" width="7%" />

⑪

</div>


## 病毒营销的特点

有吸引力的病原体

几何倍数的传播速度

高效率的接收

更新速度快
```

**qwen3-vl ref:**
```
### 3 病毒营销理论

#### 病毒营销的特点

- 有吸引力的病原体
- 几何倍数的传播速度
- 高效率的接收
- 更新速度快
```

**rapidocr+alpha lines:**
```
3
病毒营销理论
病毒营销的特点
有吸引力的病原体
几何倍数的传播速度
高效率的接收
更新速度快
```

---

## 第二章 网络营销-1 page 74 (s074_1) a53a5a47df 1684x966 slide_chars=0 vl_sec=2.76

**VL blocks:**
[paragraph_title] 4 体验营销理论
[image] ?
[paragraph_title] 体验形式
[text] 感官体验
思维体验
行动体验
[text] 
[text] 
[text] 情感体验
关联体验
[text] 

**VL md:**
```
## 4 体验营销理论

<div style="text-align: center;"><img src="imgs/img_in_image_box_281_156_532_361.jpg" alt="Image" width="14%" />

?

</div>


## 体验形式

感官体验

思维体验

行动体验





情感体验

关联体验


```

**qwen3-vl ref:**
```
### 4 体验营销理论

#### 体验形式

- 感官体验
- 思维体验
- 行动体验
- 情感体验
- 关联体验
```

**rapidocr+alpha lines:**
```
4
体验营销理论
体验形式
感官体验
思维体验
行动体验
情感体验
关联体验
```

---

## 第二章 网络营销-1 page 76 (s076_1) 192f369230 1690x1040 slide_chars=0 vl_sec=2.82

**VL blocks:**
[paragraph_title] 4 体验营销理论
[image] ?
[paragraph_title] 体验营销的特点
[text] 关注顾客体验
[text] 以体验为导向设计、制作和销售企业的产品
[text] 关注消费情景
[text] 顾客既是理性的又是感性的
[text] 体验要有“主题”
[text] 方法和工具有多种来源

**VL md:**
```
## 4 体验营销理论

<div style="text-align: center;"><img src="imgs/img_in_image_box_293_157_533_357.jpg" alt="Image" width="14%" />

?

</div>


## 体验营销的特点

关注顾客体验

以体验为导向设计、制作和销售企业的产品

关注消费情景

顾客既是理性的又是感性的

体验要有“主题”

方法和工具有多种来源
```

**qwen3-vl ref:**
```
### 4 体验营销理论

#### 体验营销的特点

- 关注顾客体验
- 以体验为导向设计、制作和销售企业的产品
- 关注消费情景
- 顾客既是理性的又是感性的
- 体验要有“主题”
- 方法和工具有多种来源
```

**rapidocr+alpha lines:**
```
4
体验营销理论
体验营销的特点
关注顾客体验
以体验为导向设计、制作和销售企业的产品
关注消费情景
顾客既是理性的又是感性的
体验要有“主题
方法和工具有多种来源
```

---

## 第二章 网络营销-1 page 78 (s078_1) 979f0c77bc 960x540 slide_chars=0 vl_sec=2.54

**VL blocks:**
[paragraph_title] 01
[content] 一、网络营销初始岗位
网店运营专员
网络营销专员
网络推广专员
文案专员
客服专员

**VL md:**
```
## 01

一、网络营销初始岗位  
网店运营专员  
网络营销专员  
网络推广专员  
文案专员  
客服专员
```

**qwen3-vl ref:**
```
### 一、网络营销初始岗位
- 网店运营专员
- 网络营销专员
- 网络推广专员
- 文案专员
- 客服专员
```

**rapidocr+alpha lines:**
```
一、网络营销初始岗位
01
网店运营专员
网络营销专员
网络推广专员
文案专员
客服专员
```

---

## 第二章 网络营销-1 page 84 (s084_1) 40141e20a5 960x540 slide_chars=0 vl_sec=2.53

**VL blocks:**
[paragraph_title] 01
[content] 二、网络营销中层岗位
网店运营主管

➢ 网络营销主管

➢ 网络推广主管

➢ 客服主管

**VL md:**
```
## 01

二、网络营销中层岗位  
网店运营主管  
  
➢ 网络营销主管  
  
➢ 网络推广主管  
  
➢ 客服主管
```

**qwen3-vl ref:**
```
### 二、网络营销中层岗位
- 网店运营主管
- 网络营销主管
- 网络推广主管
- 客服主管
```

**rapidocr+alpha lines:**
```
二、网络营销中层岗位
01
网店运营主管
网络营销主管
网络推广主管
客服主管
```

---

## 第二章 网络营销-1 page 89 (s089_1) 1f4e88a36f 960x540 slide_chars=0 vl_sec=2.68

**VL blocks:**
[paragraph_title] 01
[content] 三、网络营销发展岗位
网店运营经理
网络营销经理
网络推广经理
客服经理

**VL md:**
```
## 01

三、网络营销发展岗位  
网店运营经理  
网络营销经理  
网络推广经理  
客服经理
```

**qwen3-vl ref:**
```
### 三、网络营销发展岗位
- 网店运营经理
- 网络营销经理
- 网络推广经理
- 客服经理
```

**rapidocr+alpha lines:**
```
三、网络营销发展岗位
01
网店运营经理
网络营销经理
网络推广经理
客服经理
```

---

## 第二章 网络营销-1 page 96 (s096_1) a89f49346e 960x540 slide_chars=0 vl_sec=3.28

**VL blocks:**
[paragraph_title] 2.网络营销岗位职业规划
[image] 
[image] 20000以上
8000—15000
3-5年
5000—7500
1-3年
3000—6000
6个月以上
3000—6000
网站运营总监
电子商务总监
网络营销总监
互联网自主创业
应届毕业生
互联网产品总监
品牌营销策划与管理
移动互联网产品总监
网站运营主管/专业
网络工程师
媒体运营管理
网络编辑
互联网产品经理
电子商务专员
SEO专员

**VL md:**
```
### 2. 网络营销岗位职业规划

<div style="text-align: center;"><img src="imgs/img_in_image_box_163_232_324_450.jpg" alt="Image" width="16%" />



</div>


<div style="text-align: center;"><img src="imgs/img_in_image_box_346_85_826_508.jpg" alt="Image" width="50%" />

20000以上
8000—15000
3-5年
5000—7500
1-3年
3000—6000
6个月以上
3000—6000
网站运营总监
电子商务总监
网络营销总监
互联网自主创业
应届毕业生
互联网产品总监
品牌营销策划与管理
移动互联网产品总监
网站运营主管/专业
网络工程师
媒体运营管理
网络编辑
互联网产品经理
电子商务专员
SEO专员

</div>

```

**qwen3-vl ref:**
```
### 2.网络营销岗位职业规划

#### 应届毕业生
- 薪资范围：3000—6000
- 工作经验要求：无（或0经验）
- 岗位方向：
  - 网站工程师
  - 网络编辑
  - 电子商务专员
  - SEO专员
  - 媒体运营管理
  - 互联网产品经理

#### 6个月以上
- 薪资范围：5000—7500
- 工作经验要求：6个月以上
- 岗位方向：
  - 品牌营销策划与管理
  - 网站运营主管/专业
  - 移动互联网产品总监

#### 1-3年
- 薪资范围：8000—15000
- 工作经验要求：1-3年
- 岗位方向：
  - 网络营销总监
  - 互联网产品总监
  - 移动互联网产品总监

#### 3-5年
- 薪资范围：20000以上
- 工作经验要求：3-5年
- 岗位方向：
  - 网站运营总监
  - 电子商务总监
  - 互联网自主创业
```

**rapidocr+alpha lines:**
```
2.网络营销岗位职业规划
20000以上
8000-15000
3-5年
5000-7500
1-3年
3000-6000
网站运营总监
6个月以上
电子商务总监
网络营销总监
应届毕业生
互联网产品总监
互联网自主创业
品牌营销策划与管理移动互联网产品总监
网站运营主管/专业
网站工程师媒体运营管理
网络编辑
互联网产品经理
电子商务专员
SEO专员
```

---

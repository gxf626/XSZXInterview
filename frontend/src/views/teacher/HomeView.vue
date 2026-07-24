<template>
  <div class="page-card">
    <h2 class="page-title">讲师首页</h2>
    <p>班级由管理员创建并分配给您。请进入「我的班级」管理本班学员、查看面试报告。</p>
    <p class="tip">新增学员账号规则：班级名称 + 姓名拼音首字母；初始密码为身份证后六位（请线下告知）。</p>
    <el-button type="primary" @click="$router.push('/teacher/classes')">进入我的班级</el-button>
  </div>
</template>

<style scoped>
.tip { color: #6b7280; margin: 8px 0 16px; }
</style>

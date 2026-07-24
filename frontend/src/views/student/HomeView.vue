<template>
  <div class="page-card">
    <h2 class="page-title">学员首页</h2>
    <el-row :gutter="16">
      <el-col :span="12" style="margin-bottom: 16px">
        <el-card shadow="hover">
          <h3>个人资料</h3>
          <p>维护姓名与 1～3 个目标岗位</p>
          <el-button @click="$router.push('/student/profile')">去设置</el-button>
        </el-card>
      </el-col>
      <el-col :span="12" style="margin-bottom: 16px">
        <el-card shadow="hover">
          <h3>上传简历</h3>
          <p>先完成简历解析，再开始面试</p>
          <el-button type="primary" @click="$router.push('/student/resume')">去上传</el-button>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="hover">
          <h3>开始面试</h3>
          <p>练习 / 考核，技术 / 人事 / 综合</p>
          <el-button type="primary" @click="$router.push('/student/interview/new')">去面试</el-button>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="hover">
          <h3>历史记录</h3>
          <p>查看过往场次与报告</p>
          <el-button @click="$router.push('/student/history')">去查看</el-button>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>
